import asyncio, time
from typing import Dict, Any, Callable
from collections import deque

class TaskQueue:
    def __init__(self):
        self.queue = deque()
        self.results: Dict[str, Any] = {}
    
    def submit(self, task_id: str, fn: Callable, *args, **kwargs):
        self.queue.append((task_id, fn, args, kwargs))
    
    async def run_once(self):
        if not self.queue:
            return
        task_id, fn, args, kwargs = self.queue.popleft()
        start = time.time()
        try:
            res = fn(*args, **kwargs)
            self.results[task_id] = {"status":"done","result":res,"ms":int(1000*(time.time()-start))}
        except Exception as e:
            self.results[task_id] = {"status":"error","error":str(e)}
    
    def get(self, task_id: str):
        return self.results.get(task_id, {"status":"pending"})
    
GLOBAL_Q = TaskQueue()
