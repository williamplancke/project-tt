# Coding agent instructions

Follow these conventions when writing or editing Python in this repository.

## Formatting and imports

- Use single quotes for string literals.
- Keep arguments in a function call or declaration either all on one line or one per line. Do not mix the two layouts in the same argument list.
- Use f-strings for string interpolation.
- Prefer importing modules and accessing members through their namespaces (for example, `import json` and `json.dumps(...)`).
- Separate imports into groups with blank lines, in this order: standard library, third-party packages, and project packages.
- Add type hints to function parameters and return values.
- Put a blank line before a `return` or `break` if it is at the same indentation level as the preceding line, so the control-flow change stands out.

## State and control flow

- Use types that make invalid states difficult or impossible to represent. Where types cannot express an internal invariant cleanly, use an assertion. Do not use assertions to validate external input.
- Keep the main path easy to follow. Handle special cases with early returns instead of mixing exceptions, `continue`, `break`, and early returns in the same function.
- Use `match` instead of an `if`/`elif` chain when branching on the same value.
- When a `match` is intended to be exhaustive, end it with `case _:` and `assert False` to flag unexpected values. Do not rely on Pylance to flag missing cases, particularly for enums.

## Error handling

- Catch only the specific exceptions you expect and can handle. Avoid `except Exception` and bare `except:`. `except Exception` can hide bugs such as `AssertionError`; bare `except:` can also swallow `KeyboardInterrupt`.
- Keep each `try` block limited to the lines that can raise the expected exception.
- For expected, routine failures, prefer returning `None` or a boolean when it clearly represents the outcome. Make sure callers check the return value.
