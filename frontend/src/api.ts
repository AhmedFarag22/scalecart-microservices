import axios from 'axios';
import {useAuth} from './stores';
import type {User,Product,Stock,Order,Page,ProductInput,Fulfillment} from './types';
export const api=axios.create({baseURL:'/api',timeout:100000});
api.interceptors.request.use(config=>{
  const token=useAuth.getState().token;
  if(token&&!config.headers.Authorization)config.headers.Authorization='Bearer '+token;
  return config;
});
api.interceptors.response.use(r=>r,error=>{
  if(error.response?.status===401 && error.config?.headers?.Authorization && !error.config?.url?.includes('/auth/login')){
    const current=useAuth.getState().token;
    if(error.config.headers.Authorization==='Bearer '+current)useAuth.getState().logout();
  }
  return Promise.reject(error);
});
export function errorText(e:unknown):string{
  if(axios.isAxiosError(e)){
    const detail=e.response?.data?.detail;
    if(typeof detail==='string')return detail;
    if(Array.isArray(detail))return detail.map(x=>x.msg).join('; ');
    if(e.response?.status===429)return 'Too many requests. Wait a moment and try again.';
    if(!e.response)return 'Connection interrupted. Check the connection and retry.';
  }
  return e instanceof Error?e.message:'Unexpected error';
}
export const get=<T,>(path:string,params?:Record<string,unknown>)=>api.get<T>(path,{params}).then(r=>r.data);
export const login=async(email:string,password:string)=>{
  const {data}=await api.post<{access_token:string}>('/auth/login',{email,password});
  const me=await api.get<User>('/auth/me',{headers:{Authorization:'Bearer '+data.access_token}});
  return {user:me.data,token:data.access_token};
};
export const register=(name:string,email:string,password:string)=>api.post<User>('/auth/register',{name,email,password});
export const products=(params:Record<string,unknown>)=>get<Page<Product>>('/products',params);
export const product=(id:string)=>get<Product>('/products/'+id);
export async function stock(id:string):Promise<Stock>{
  try{return await get<Stock>('/inventory/stock/'+id)}catch(e){if(axios.isAxiosError(e)&&e.response?.status===404)return {product_id:id,available_quantity:0,reserved_quantity:0,sold_quantity:0,updated_at:''};throw e;}
}
export const stockBatch=(ids:string[])=>get<Record<string,number>>('/inventory/stock/batch',{ids:ids.join(',')});
export const createOrder=(items:{product_id:string;quantity:number}[],key:string)=>api.post<Order>('/orders',{items},{headers:{'Idempotency-Key':key}}).then(r=>r.data);
export const orders=(page:number)=>get<Order[]>('/orders',{page,limit:20});
export const adminProducts=(page:number,search:string)=>get<Page<Product>>('/admin/products',{page,limit:20,search});
export const saveProduct=(data:ProductInput,id?:string)=>id?api.put<Product>('/products/'+id,data):api.post<Product>('/products',data);
export const archiveProduct=(id:string)=>api.delete('/products/'+id);
export const restoreProduct=(id:string)=>api.post('/admin/products/'+id+'/restore');
export const addStock=(product_id:string,quantity:number)=>api.post<Stock>('/inventory/stock',{product_id,quantity});
export const updateFulfillment=(id:string,status:Fulfillment)=>api.patch<Order>('/admin/orders/'+id+'/fulfillment',{status});
