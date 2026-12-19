import os,json,logging,hashlib
from redis import Redis
from redis.exceptions import RedisError
from common.web import jsonable

client=Redis.from_url(os.environ["REDIS_URL"],decode_responses=True,socket_timeout=1,socket_connect_timeout=1)
log=logging.getLogger(__name__)
def key(params):
    try:
        version=client.get("catalog:version") or "0"
        return "catalog:list:"+version+":"+hashlib.sha256(json.dumps(params,sort_keys=True,default=str).encode()).hexdigest()
    except RedisError:
        return None
def get(cache_key):
    if cache_key:
        try:
            raw=client.get(cache_key)
            return json.loads(raw) if raw else None
        except (RedisError,ValueError):
            pass
def put(cache_key,value):
    if cache_key:
        try:
            client.setex(cache_key,60,json.dumps(jsonable(value)))
        except RedisError:
            pass
def invalidate():
    try:
        client.incr("catalog:version")
    except RedisError:
        log.warning("Catalog invalidation unavailable; old entries expire in 60 seconds")
