from .widget import Widget
from .decorators import widget
from djangospice.exec.decorators import delete, get, post, patch, put

__all__ = [
    "Widget",  
    "widget",
    "delete", 
    "get", 
    "post", 
    "patch", 
    "put"
]