from .widget import Widget
from .decorators import widget
from djangospice.exec.decorators import (
    delete, 
    get, 
    patch, 
    post, 
    put
)

__all__ = [
    "Widget",  
    "widget",
    "delete", 
    "get",  
    "patch", 
    "post", 
    "put"
]