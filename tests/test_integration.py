"""Run only against a local throwaway Compose project. Creates disposable records."""
import os,time,unittest,uuid
from concurrent.futures import ThreadPoolExecutor
import httpx

BASE=os.getenv("API_URL","http://localhost:8080/api")
ENABLED=os.getenv("RUN_INTEGRATION")=="1"
DIRECT=os.getenv("INVENTORY_DIRECT_URL")
PASSWORD=os.getenv("SEED_CUSTOMER_PASSWORD","ScaleCart@123")

@unittest.skipUnless(ENABLED,"set RUN_INTEGRATION=1 for a live stack")
class APIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=httpx.Client(base_url=BASE,timeout=100)
        cls.admin=cls.login(os.getenv("SEED_ADMIN_EMAIL","admin@scalecart.com"),os.getenv("SEED_ADMIN_PASSWORD","ScaleCart@123"))
        cls.customer=cls.new_customer()
        cls.other=cls.new_customer()
    @classmethod
    def tearDownClass(cls):cls.client.close()
    @classmethod
    def login(cls,email,password):
        r=cls.client.post("/auth/login",json={"email":email,"password":password});r.raise_for_status()
        return r.json()["access_token"]
    @classmethod
    def new_customer(cls):
        email=f"test-{uuid.uuid4().hex[:12]}@scalecart.com"
        r=cls.client.post("/auth/register",json={"name":"Integration User","email":email,"password":PASSWORD});r.raise_for_status()
        return cls.login(email,PASSWORD)
    @staticmethod
    def h(token,**extra):return {"Authorization":"Bearer "+token,**extra}
    def create_product(self,quantity):
        r=self.client.post("/products",headers=self.h(self.admin),json={"name":"Integration "+uuid.uuid4().hex[:8],"category":"Test","description":"Concurrency and RBAC test item","price":"10.10"});r.raise_for_status()
        pid=r.json()["id"]
        if quantity:
            self.client.post("/inventory/stock",headers=self.h(self.admin),json={"product_id":pid,"quantity":quantity}).raise_for_status()
        return pid
    def order(self,items,key,token=None):
        return self.client.post("/orders",headers=self.h(token or self.customer,**{"Idempotency-Key":key}),json={"items":items})
    def wait(self,oid,token=None):
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            r=self.client.get("/orders/"+oid,headers=self.h(token or self.customer));r.raise_for_status()
            o=r.json()
            if o["status"] in ("CONFIRMED","FAILED"):return o
            time.sleep(1)
        self.fail("Order processing timeout")
    def test_roles(self):
        self.assertEqual(self.client.get("/admin/users").status_code,401)
        self.assertEqual(self.client.get("/admin/users",headers=self.h(self.customer)).status_code,403)
        self.assertEqual(self.client.get("/admin/users",headers=self.h(self.admin)).status_code,200)
        self.assertEqual(self.client.post("/inventory/batches/reserve",json={}).status_code,403)
    def test_idempotency_and_owner(self):
        pid=self.create_product(10);items=[{"product_id":pid,"quantity":2}];key=str(uuid.uuid4())
        first=self.order(items,key);self.assertEqual(first.status_code,202)
        second=self.order(items,key);self.assertEqual(second.json()["id"],first.json()["id"])
        self.assertEqual(self.order([{"product_id":pid,"quantity":3}],key).status_code,409)
        oid=first.json()["id"]
        final=self.wait(oid);self.assertEqual(final["status"],"CONFIRMED")
        self.assertEqual(final["total_amount"],"20.20")
        self.assertEqual(self.client.get("/orders/"+oid,headers=self.h(self.other)).status_code,404)
        stock=self.client.get("/inventory/stock/"+pid).json();self.assertEqual(stock["available_quantity"],8)
        self.assertEqual(stock["sold_quantity"],2)
        self.assertEqual(self.client.patch(f"/admin/orders/{oid}/fulfillment",headers=self.h(self.admin),json={"status":"SHIPPED"}).status_code,409)
        self.assertEqual(self.client.patch(f"/admin/orders/{oid}/fulfillment",headers=self.h(self.admin),json={"status":"PACKED"}).status_code,200)
    def test_atomic_multi_product(self):
        good=self.create_product(5);missing=self.create_product(0)
        r=self.order([{"product_id":good,"quantity":2},{"product_id":missing,"quantity":1}],str(uuid.uuid4()));r.raise_for_status()
        self.assertEqual(self.wait(r.json()["id"])["status"],"FAILED")
        self.assertEqual(self.client.get("/inventory/stock/"+good).json()["available_quantity"],5)
    def test_stock_batch(self):
        first=self.create_product(9);second=self.create_product(2);missing=str(uuid.uuid4())
        r=self.client.get("/inventory/stock/batch",params={"ids":",".join([first,second,missing])})
        r.raise_for_status()
        self.assertEqual(r.json(),{first:9,second:2,missing:0})

    @unittest.skipUnless(DIRECT,"set INVENTORY_DIRECT_URL to test private concurrency")
    def test_direct_inventory_race(self):
        pid=self.create_product(1)
        key=os.environ["INTERNAL_API_KEY"]
        def reserve(oid):
            return httpx.post(DIRECT+"/inventory/batches/reserve",headers={"x-internal-key":key},json={"order_id":oid,"items":[{"product_id":pid,"quantity":1}]},timeout=20)
        oids=[str(uuid.uuid4()) for _ in range(8)]
        with ThreadPoolExecutor(8) as pool:
            results=list(pool.map(reserve,oids))
        self.assertEqual([r.status_code for r in results].count(200),1)
        self.assertEqual([r.status_code for r in results].count(409),7)
        winner=next(oid for oid,r in zip(oids,results) if r.status_code==200)
        self.assertEqual(reserve(winner).status_code,200)
        state=self.client.get("/inventory/stock/"+pid).json()
        self.assertEqual((state["available_quantity"],state["reserved_quantity"]),(0,1))
        for _ in range(2):
            r=httpx.post(DIRECT+f"/inventory/batches/{winner}/confirm",headers={"x-internal-key":key});r.raise_for_status()
        self.assertEqual(self.client.get("/inventory/stock/"+pid).json()["sold_quantity"],1)

    def test_last_item_concurrency(self):
        pid=self.create_product(1);items=[{"product_id":pid,"quantity":1}]
        with ThreadPoolExecutor(8) as pool:
            responses=list(pool.map(lambda _:self.order(items,str(uuid.uuid4())),range(8)))
        for r in responses:r.raise_for_status()
        final=[self.wait(r.json()["id"])["status"] for r in responses]
        self.assertEqual(final.count("CONFIRMED"),1);self.assertEqual(final.count("FAILED"),7)
        self.assertEqual(self.client.get("/inventory/stock/"+pid).json()["available_quantity"],0)

if __name__=="__main__":unittest.main()
