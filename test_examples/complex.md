# Python File Analysis: `test_examples/complex.py`

## Overview
**A complex example demonstrating advanced Python features.**

- **Entry point**: `main()` (guarded by `if __name__ == "__main__"`)
- **Classes**: `APIResponse`, `BaseAPIClient`, `APIClient`
- **Functions**: `retry_on_failure`, `validate_input`, `process_api_response`, `main`
- **Nested Functions**: 3
- **Dependencies**: `abc`, `dataclasses`, `functools`, `json`, `pathlib`, `typing`

## File Metadata
- **Filename**: `test_examples/complex.py`
- **Size**: 4891 bytes
- **Lines**: 165 lines
- **Status**: Successfully parsed

## Static Analysis
- ⚠️ `List` is imported but never used within this file
- ⚠️ `Path` is imported but never used within this file
- 💡 `retry_on_failure()` is missing a return type annotation
- 💡 `retry_on_failure.decorator.wrapper()` is missing a return type annotation
- 💡 `validate_input.wrapper()` is missing a return type annotation
- 📝 Nested function `retry_on_failure.decorator` is missing a docstring
- 📝 Nested function `retry_on_failure.decorator.wrapper` is missing a docstring
- 📝 Nested function `validate_input.wrapper` is missing a docstring

## Import Statements
- **Standard Library**:
  - `abc`
  - `dataclasses`
  - `functools`
  - `json`
  - `pathlib`
  - `typing`

## Global Constants & Variables
- **Constants**:
  - `API_BASE_URL` = `'https://api.example.com/v1'`
  - `DEFAULT_TIMEOUT` = `30.0`
  - `MAX_RETRIES` = `3`
- **Variables**:
  - `_request_count` = `0`
  - `_session_cache` = `{}`

## Module-Level Code

```python
if __name__ == "__main__":
    main()
```

## Class Definitions
### `class APIResponse`
**Description**: Data class representing an API response.

**Decorators**: `@dataclass`

**Fields**:

- `status_code`: `int`
- `data`: `Dict`
- `headers`: `Optional[Dict]` = `None`

**Methods**:

#### `is_success(self) -> bool`
*Check if the response indicates success.*

```python
return 200 <= self.status_code < 300
```

### `class BaseAPIClient(ABC)`
**Description**: Abstract base class for API clients.

**Methods**:

#### `__init__(self, base_url: str, timeout: float = 30.0)`
```python
self.base_url = base_url
self.timeout = timeout
self._session = None
```

#### `get(self, endpoint: str, params: Optional[Dict] = None) -> APIResponse` `@abstractmethod`
*Make a GET request to the specified endpoint.*


#### `post(self, endpoint: str, data: Dict) -> APIResponse` `@abstractmethod`
*Make a POST request to the specified endpoint.*


### `class APIClient(BaseAPIClient)`
**Description**: Concrete implementation of an API client.

**Methods**:

#### `__init__(self, base_url: str, api_key: str, timeout: float = 30.0)`
```python
super().__init__(base_url, timeout)
self.api_key = api_key
self._headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}
```

#### `get(self, endpoint: str, params: Optional[Dict] = None) -> APIResponse` `@retry_on_failure(max_retries=MAX_RETRIES)` `@validate_input`
*Make a GET request to the specified endpoint with retry logic.*

```python
self._session_cache[endpoint] = self._session_cache.get(endpoint, 0) + 1
return APIResponse(
    status_code=200,
    data={"endpoint": endpoint, "params": params or {}},
    headers=self._headers
)
```

#### `post(self, endpoint: str, data: Dict) -> APIResponse` `@retry_on_failure(max_retries=MAX_RETRIES)`
*Make a POST request to the specified endpoint.*

```python
return APIResponse(
    status_code=201,
    data={"endpoint": endpoint, "data": data},
    headers=self._headers
)
```

## Function Definitions
### `retry_on_failure(max_retries: int = 3)`
*Decorator to retry function calls on failure.*

```python
def decorator(func: Callable) -> Callable:
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        last_exception = None
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt == max_retries - 1:
                    raise
        raise last_exception
    return wrapper
return decorator
```

#### `decorator(func: Callable) -> Callable`
*(nested in `retry_on_failure`)*

*Body shown in the enclosing function above.*

#### `wrapper(*args, **kwargs)` `@functools.wraps(func)`
*(nested in `retry_on_failure.decorator`)*

*Body shown in the enclosing function above.*

### `validate_input(func: Callable) -> Callable`
*Decorator to validate input parameters.*

```python
def wrapper(*args, **kwargs):
    # Simplified validation
    if not args:
        raise ValueError("No arguments provided")
    return func(*args, **kwargs)
return wrapper
```

#### `wrapper(*args, **kwargs)` `@functools.wraps(func)`
*(nested in `validate_input`)*

*Body shown in the enclosing function above.*

### `process_api_response(response: APIResponse) -> Dict`
*Process an API response and extract relevant data.*

```python
if not response.is_success():
    raise ValueError(f"API request failed with status {response.status_code}")

# Process the response data
processed = {
    "status": "success",
    "data": response.data,
    "timestamp": __import__('datetime').datetime.now().isoformat()
}

return processed
```

### `main() -> None`
*Main entry point demonstrating the API client usage.*

```python
client = APIClient(
    base_url=API_BASE_URL,
    api_key="demo-key-12345",
    timeout=DEFAULT_TIMEOUT
)

# Make a GET request
response = client.get("/users", params={"limit": 10})
print(f"GET request status: {response.status_code}")

# Process the response
try:
    processed_data = process_api_response(response)
    print(f"Processed data: {json.dumps(processed_data, indent=2)}")
except ValueError as e:
    print(f"Error processing response: {e}")

# Make a POST request
post_response = client.post("/users", {"name": "John Doe", "email": "john@example.com"})
print(f"POST request status: {post_response.status_code}")
```

## Code Structure Summary
- **Classes**: 3
- **Top-level Functions**: 4
- **Nested Functions**: 3
- **Methods**: 7
- **Imports**: 6
- **Constants**: 3
- **Variables**: 2

## Token Efficiency
- **Original Python file**: ~1222 tokens (4891 bytes)
- **This markdown**: ~1528 tokens (6140 bytes)
- **Comparison**: ~25% more tokens (includes structural metadata and analysis)
- **Added value**: Structured metadata, type annotations, code organization, and static analysis included
