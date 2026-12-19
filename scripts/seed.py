"""Deterministic development data; use only with a local stack."""
import os,random,time,uuid
import httpx

BASE=os.environ.get("API_URL","http://localhost:8080/api")
ADMIN_EMAIL=os.environ.get("SEED_ADMIN_EMAIL","admin@scalecart.com")
ADMIN_PASSWORD=os.environ.get("SEED_ADMIN_PASSWORD","ScaleCart@123")
CUSTOMER_PASSWORD=os.environ.get("SEED_CUSTOMER_PASSWORD","ScaleCart@123")
CATALOG={
"Electronics":[("Nova S25 Smartphone",18500),("Orbit Pro Laptop",32000),("Studio Wireless Headphones",2490),("Vista 43-inch Smart TV",17600),("Slate 10-inch Tablet",8200),("Pulse Smartwatch",2900),("Compact Wireless Mouse",570),("Mechanical Keyboard",1890),("20,000mAh Power Bank",1350),("Portable USB-C Monitor",6990)],
"Fashion":[("Essential Cotton T-Shirt",320),("Classic Denim Jeans",850),("Everyday Sneakers",1480),("Minimalist Jacket",1550),("Comfort Hoodie",750),("Cotton Polo",560),("Training Shorts",390),("Oxford Shirt",680),("Winter Coat",2100),("Classic Wristwatch",1190)],
"Home & Kitchen":[("Digital Air Fryer",3900),("Espresso Maker",4600),("Electric Kettle",590),("Compact Microwave",4200),("Stick Vacuum",2750),("Kitchen Blender",1450),("Nonstick Cookware Set",2300),("Ceramic Dinnerware Set",980),("LED Desk Lamp",410),("Water Dispenser",3500)],
"Sports & Fitness":[("Adjustable Dumbbells",2850),("Training Boxing Gloves",790),("Speed Jump Rope",290),("Resistance Band Kit",460),("Non-slip Yoga Mat",520),("Gym Backpack",620),("Doorway Pull-up Bar",950),("Cast Iron Kettlebell",1400),("Performance Trainers",1750),("Adjustable Workout Bench",3900)],
"Gaming":[("Next-gen Game Console",22500),("Handheld Gaming System",12800),("27-inch Gaming Monitor",8600),("Precision Gaming Mouse",1100),("Surround Gaming Headset",1590),("Ergonomic Gaming Chair",6250),("Wireless Game Controller",1750),("RGB Gaming Keyboard",1650),("Desktop Streaming Mic",2100),("Gaming Desk",4200)],
"Accessories":[("Laptop Backpack",780),("7-in-1 USB-C Hub",1290),("Protective Phone Case",210),("Tempered Glass Protector",150),("Wireless Charging Pad",690),("Portable Bluetooth Speaker",1190),("1TB Portable SSD",4500),("128GB Flash Drive",390),("2m HDMI Cable",270),("Aluminium Laptop Stand",800)],
}
NAMES=["Mariam Adel","Omar Hassan","Nour Ali","Youssef Ahmed","Salma Ibrahim"]
client=httpx.Client(timeout=100)
def call(method,path,token=None,allow=(),headers=None,**kwargs):
    headers=dict(headers or {})
    if token:headers["Authorization"]="Bearer "+token
    for _ in range(10):
        r=client.request(method,BASE+path,headers=headers,**kwargs)
        if r.status_code!=429:
            if r.status_code not in allow:r.raise_for_status()
            return r
        time.sleep(1)
    r.raise_for_status()
def login(email,password):
    return call("POST","/auth/login",json={"email":email,"password":password}).json()["access_token"]
def main():
    try:
        admin=login(ADMIN_EMAIL,ADMIN_PASSWORD)
        users=[]
        for i,name in enumerate(NAMES,1):
            email=f"customer{i}@scalecart.com"
            call("POST","/auth/register",allow=(409,),json={"name":name,"email":email,"password":CUSTOMER_PASSWORD})
            users.append(login(email,CUSTOMER_PASSWORD))
        existing={}
        page=1
        while True:
            data=call("GET","/admin/products",admin,params={"page":page,"limit":100}).json()
            for p in data["items"]:existing[(p["category"],p["name"])]=p
            if page>=max(1,data.get("total_pages",1)):break
            page+=1
        products=[]
        rng=random.Random(42)
        for category,entries in CATALOG.items():
            for name,price in entries:
                p=existing.get((category,name))
                if p and not p["active"]:
                    raise RuntimeError(f"Seed product archived: {name}. Restore it or use a fresh demo database.")
                if not p:
                    p=call("POST","/products",admin,json={"name":name,"category":category,"description":f"{name} designed for everyday use. A practical choice in our {category.lower()} collection.","price":str(price)+".99","image_url":None}).json()
                products.append(p)
                stock=call("GET","/inventory/stock/"+p["id"],allow=(404,))
                if stock.status_code==404:
                    call("POST","/inventory/stock",admin,json={"product_id":p["id"],"quantity":rng.randint(40,180)})
        products.sort(key=lambda p:(p["category"],p["name"]))
        rng=random.Random(42)
        submitted=[]
        for i in range(20):
            selected=rng.sample(products,rng.randint(1,3))
            items=[{"product_id":p["id"],"quantity":rng.randint(1,3)} for p in selected]
            token=users[i%len(users)]
            order=call("POST","/orders",token,headers={"Idempotency-Key":str(uuid.uuid5(uuid.NAMESPACE_DNS,f"scalecart-v2-seed-{i}"))},json={"items":items}).json()
            submitted.append((token,order["id"]))
        deadline=time.monotonic()+180
        while submitted and time.monotonic()<deadline:
            waiting=[]
            for token,oid in submitted:
                order=call("GET","/orders/"+oid,token).json()
                if order["status"]=="FAILED":raise RuntimeError(f"Seed order failed: {oid}")
                if order["status"]!="CONFIRMED":waiting.append((token,oid))
            submitted=waiting
            if submitted:time.sleep(2)
        if submitted:raise RuntimeError(f"{len(submitted)} seed orders not confirmed; check workers and retry.")
        print(f"Seed complete: {len(products)} products, {len(users)} customers, 1 admin, 20 confirmed sample orders")
    finally:client.close()
if __name__=="__main__":main()
