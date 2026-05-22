import pytest
from app.core.registry import ComponentRegistry
from app.core.exceptions import ComponentRegistrationError

def test_component_registration():
    registry = ComponentRegistry()

    @registry.register("tool", "search_tool")
    class SearchTool:
        pass

    cls = registry.get_component("tool", "search_tool")
    assert cls is SearchTool

def test_duplicate_registration_error():
    registry = ComponentRegistry()

    @registry.register("memory", "local_memory")
    class LocalMemory:
        pass

    with pytest.raises(ComponentRegistrationError):
        @registry.register("memory", "local_memory")
        class DuplicateMemory:
            pass

def test_unknown_component_type():
    registry = ComponentRegistry()
    
    with pytest.raises(ComponentRegistrationError):
        @registry.register("invalid_type", "my_component")
        class BadComponent:
            pass

def test_component_not_found():
    registry = ComponentRegistry()
    
    with pytest.raises(ComponentRegistrationError):
        registry.get_component("tool", "non_existent_tool")
