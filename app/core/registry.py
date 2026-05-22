from typing import Dict, Type, Any, Callable
from .exceptions import ComponentRegistrationError

class ComponentRegistry:
    """Central registry to dynamically track and initialize agent components."""
    
    def __init__(self):
        self._components: Dict[str, Dict[str, Type[Any]]] = {
            "tool": {},
            "planner": {},
            "executor": {},
            "router": {},
            "memory": {}
        }

    def register(self, component_type: str, name: str) -> Callable:
        """Decorator to register a component class."""
        def decorator(cls: Type[Any]) -> Type[Any]:
            if component_type not in self._components:
                raise ComponentRegistrationError(f"Unknown component type: {component_type}")
            if name in self._components[component_type]:
                raise ComponentRegistrationError(f"Component '{name}' already registered under type '{component_type}'.")
            self._components[component_type][name] = cls
            return cls
        return decorator

    def get_component(self, component_type: str, name: str) -> Type[Any]:
        """Retrieve a registered component class."""
        if component_type not in self._components:
            raise ComponentRegistrationError(f"Unknown component type: {component_type}")
        cls = self._components[component_type].get(name)
        if not cls:
            raise ComponentRegistrationError(f"Component '{name}' not found under type '{component_type}'.")
        return cls

# Global default registry
default_registry = ComponentRegistry()

def register_tool(name: str):
    return default_registry.register("tool", name)

def register_planner(name: str):
    return default_registry.register("planner", name)

def register_executor(name: str):
    return default_registry.register("executor", name)

def register_router(name: str):
    return default_registry.register("router", name)

def register_memory(name: str):
    return default_registry.register("memory", name)
