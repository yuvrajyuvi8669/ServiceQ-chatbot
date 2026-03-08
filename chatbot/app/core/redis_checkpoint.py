import json
import redis
from langgraph.checkpoint.base import BaseCheckpointSaver

redis_client = redis.Redis(
    host="servicq-redis-4wcsdp.serverless.ap-southeast-2.cache.amazonaws.com",
    port=6379,
    ssl=True,
    decode_responses=True
)

print(redis_client.ping())

class RedisCheckpointSaver(BaseCheckpointSaver):

    def __init__(self, prefix="serviceq_session"):
        self.prefix = prefix

    def _key(self, thread_id):
        return f"{self.prefix}:{thread_id}"

    # LOAD CHECKPOINT
    def get_tuple(self, config):

        thread_id = config["configurable"]["thread_id"]

        data = redis_client.get(self._key(thread_id))

        if not data:
            return None

        checkpoint = json.loads(data)

        return config, checkpoint

    # SAVE CHECKPOINT
    def put_tuple(self, config, checkpoint, metadata=None):

        thread_id = config["configurable"]["thread_id"]

        redis_client.set(
            self._key(thread_id),
            json.dumps(checkpoint),
            ex=3600
        )

        return config