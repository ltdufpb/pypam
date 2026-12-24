import uvicorn

from . import config
from .app import app

uvicorn.run(app, host=config.HOST, port=config.PORT)
