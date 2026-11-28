---
name: formal-code-logic
description: Enforce explicit, formally structured control flow when generating, modifying, refactoring, or reviewing source code. Prefer explicit conditional branches, declarative loop termination conditions, and predictable execution paths over implicit branching and abrupt control transfers.
---

# Structured Control Flow

## Objective

Prefer formally structured logic that explicitly represents the semantic relationships between conditions, branches, iterations, and termination criteria.

Prioritize logical completeness, semantic clarity, deterministic execution paths, and maintainability over syntactic brevity.

## Principles

- Make control flow explicit rather than implicit.
- Represent mutually exclusive execution paths using mutually exclusive conditional branches.
- Express loop termination criteria in the loop condition whenever possible.
- Avoid unnecessary discontinuities in sequential execution.
- Do not rely on implicit fall-through behavior when an explicit branch more accurately represents the intended logic.
- Preserve correctness and behavioral equivalence when refactoring existing code, unless this skill is explicitly invoked.

## Conditional Branching

When conditions represent mutually exclusive alternatives, use an explicit `if` / `elif` / `else` structure.

Do not use sequential `if` statements to represent mutually exclusive alternatives merely because a preceding `return` statement prevents subsequent statements from being executed.

### Avoid

```python
def _wrap(value: Any) -> Any:
    """Convert mappings into `Config` instances, recursively."""
    if isinstance(value, Config):
        return value
    if isinstance(value, Mapping):
        return Config(value)
    if isinstance(value, list):
        return [_wrap(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_wrap(item) for item in value)
    return value
```

### Prefer

```python
def _wrap(value: Any) -> Any:
    """Convert mappings into `Config` instances, recursively."""
    if isinstance(value, Config):
        return value
    elif isinstance(value, Mapping):
        return Config(value)
    elif isinstance(value, list):
        return [_wrap(item) for item in value]
    elif isinstance(value, tuple):
        return tuple(_wrap(item) for item in value)
    else:
        return value
```

Use independent `if` statements only when the conditions represent semantically independent decisions.

### Primary logical truth appears first

In conditional sentences, the most important logical consequence should appear first, followed by any exceptions or less significant consequences.

Avoid:

```python
def __getattr__(self, name: str) -> Any:
    if name.startswith('__'):
        raise AttributeError(name)
    return self[self._key_for(name)]
```

Prefer:

```python
def __getattr__(self, name: str) -> Any:
    if not name.startswith('__'):
        return self[self._key_for(name)]
    else:
        raise AttributeError(name)
```

## Loop Control

Avoid statements that interrupt the normal execution or termination of a loop, including:

- `break`
- `continue`
- `return` from within a loop

Instead:

- Include termination criteria explicitly in the loop condition.
- Use conditional branches to determine which operations are performed during each iteration.
- Use explicit state variables when termination depends on a condition discovered during iteration.
- Return computed results after the loop has terminated.
- Prefer declarative iteration constructs when they express the intended operation without introducing implicit or ambiguous behavior.

### Loop Termination

Avoid:

```python
items = [1, 3, 5, 7, 9, 11]
target = 7

for i, item in enumerate(items):
    if item == target:
        break
```

Prefer:

```python
items = [1, 3, 5, 7, 9, 11]
target = 7

i, item = 0, None

while (item is None) and (i < len(items)):
    if items[i] == target:
        item = items[i]
    else:
        i += 1
```

### Conditional Iteration

Avoid:

```python
for item in items:
    if not is_valid(item):
        continue
    process(item)
```

Prefer:

```python
for item in items:
    if is_valid(item):
        process(item)
```

### Returning from Loops

Avoid:

```python
def contains(items: list[int], target: int) -> bool:
    for item in items:
        if item == target:
            return True
    return False
```

Prefer:

```python
def contains(items: list[int], target: int) -> bool:
    i, found = 0, False

    while (not found) and (i < len(items)):
        if items[i] == target:
            found = True
        else:
            i += 1

    return found
```

Alternatively, when a declarative language construct directly represents the intended semantics, prefer it over manually managed iteration:

```python
def contains(items: list[int], target: int) -> bool:
    return target in items
```

## State and Termination

When implementing explicit loop control:

- Initialize all state variables before entering the loop.
- Use unambiguous termination conditions.
- Distinguish sentinel values from valid data values.
- Avoid truthiness-based conditions when valid values may evaluate to `False`.
- Ensure that every execution path either advances the iteration or satisfies a termination condition.
- Ensure that the final state correctly represents the outcome of the operation.

## Language Applicability

Apply these principles independently of the programming language.

Use the corresponding native language constructs, including exhaustive pattern matching, conditional expressions, and declarative collection operations, when they provide equivalent or greater semantic clarity.

The Python examples illustrate the principles rather than limit their applicability.

## Validation

Before finalizing generated or modified code, verify that:

- Mutually exclusive branches are explicitly represented.
- Conditional structures accurately reflect their semantic relationships.
- Loop termination criteria are explicitly defined.
- Loops do not contain unnecessary abrupt control transfers.
- Iteration state progresses predictably.
- Boundary conditions and falsy values are handled correctly.
- Refactoring preserves the intended behavior.
- Any deviation from these principles is explicitly justified.
