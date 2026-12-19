import {create} from 'zustand';
import {persist,createJSONStorage} from 'zustand/middleware';
import type {Product,User} from './types';
export const useAuth=create<{token:string|null;user:User|null;login:(token:string,user:User)=>void;logout:()=>void}>()(persist(set=>({
  token:null,user:null,login:(token,user)=>set({token,user}),logout:()=>set({token:null,user:null})
}),{name:'scalecart-v2-auth',storage:createJSONStorage(()=>sessionStorage)}));
export type CartItem={product:Product;quantity:number};
export const useCart=create<{items:CartItem[];add:(product:Product)=>void;quantity:(id:string,n:number)=>void;clear:()=>void}>()(persist(set=>({
  items:[],add:product=>set(state=>{
    const found=state.items.find(x=>x.product.id===product.id);
    if(found)return {items:state.items.map(x=>x.product.id===product.id?{product,quantity:Math.min(1000,x.quantity+1)}:x)};
    if(state.items.length>=20)return state;
    return {items:[...state.items,{product,quantity:1}]};
  }),
  quantity:(id,n)=>set(state=>({items:state.items.map(x=>x.product.id===id?{...x,quantity:Math.min(1000,Math.max(0,Math.floor(n)))}:x).filter(x=>x.quantity>0)})),clear:()=>set({items:[]})
}),{name:'scalecart-v2-cart'}));
