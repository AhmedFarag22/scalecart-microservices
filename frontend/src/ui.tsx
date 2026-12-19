import type {ReactNode} from 'react';
import {Package,Search,ShoppingBag,AlertCircle,ChevronLeft,ChevronRight} from 'lucide-react';
import {Link} from 'react-router-dom';
import type {Product,Order} from './types';
import {money,short} from './types';
import {errorText} from './api';

export function Brand(){return <Link className="brand" to="/"><span className="brand-icon"><ShoppingBag size={21}/></span>ScaleCart</Link>}
export function ErrorMessage({error}:{error:unknown}){return <div className="error" role="alert"><AlertCircle size={18}/>{errorText(error)}</div>}
export function Busy(){return <div className="placeholder">Loading…</div>}
export function Empty({children}:{children:ReactNode}){return <div className="placeholder"><Package size={32}/>{children}</div>}
export function Pager({page,total,limit=20,onChange}:{page:number;total:number;limit?:number;onChange:(page:number)=>void}){const last=Math.max(1,Math.ceil(total/limit));return <div className="pager"><button className="secondary" disabled={page<=1} onClick={()=>onChange(page-1)}><ChevronLeft size={16}/>Previous</button><span>Page {page} of {last}</span><button className="secondary" disabled={page>=last} onClick={()=>onChange(page+1)}>Next<ChevronRight size={16}/></button></div>}
export function SearchField({value,onChange,placeholder='Search…'}:{value:string;onChange:(value:string)=>void;placeholder?:string}){return <label className="search"><Search size={18}/><input value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder}/></label>}
export function ProductImage({product}:{product:Product}){return <div className="product-image">{product.image_url?<img src={product.image_url} alt={product.name} loading="lazy" onError={e=>{e.currentTarget.hidden=true}}/>:<Package size={55} strokeWidth={1.2}/>}</div>}
export function Status({value}:{value:string}){return <span className={'status '+value.toLowerCase()}>{value.replaceAll('_',' ')}</span>}
export function OrderCard({order,children}:{order:Order;children?:ReactNode}){return <article className="panel order-card"><div className="split"><div><strong>Order #{short(order.id)}</strong><p className="muted">{new Date(order.created_at).toLocaleString()}</p></div><Status value={order.status}/></div><div className="order-items">{order.items.map(i=><div className="split" key={i.product_id}><span>{i.product_name} × {i.quantity}</span><span>{money(i.unit_price)} each</span></div>)}</div><div className="split"><div>{order.status==='CONFIRMED'&&<Status value={order.fulfillment_status}/>}</div><strong>{money(order.total_amount)}</strong></div>{order.failure_reason&&<p className="muted">{order.failure_reason}</p>}{children}</article>}
