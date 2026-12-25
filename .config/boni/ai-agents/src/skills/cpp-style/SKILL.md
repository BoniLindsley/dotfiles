---
name: cpp-style
description: >
  C++ style and toolchain preferences.
  Apply when writing, reviewing, or refactoring C++ code.
  Covers header guards, include groups, naming, return types,
  logical operator keywords, class design and member order,
  inline vs. translation units, build system (CMake),
  and testing framework (Catch2).
metadata:
  version: 1.2.0
---

These are preferences for code without a convention of its own.
Where the codebase already follows a different one,
follow the codebase, and where it mixes several,
follow the code nearest to the change.
When given file paths,
review or rewrite them to conform to this guide,
and say where the codebase's convention was kept instead.

## Header Guards

Use `#pragma once` at the top of every header file.
Do not use `#ifndef`/`#define`/`#endif` guards.

```cpp
#pragma once

// header content
```

## Includes

Group includes under a comment each, in the order below,
leaving out empty groups,
and sort them alphabetically within each group.
Group the includes inside an `#if` block the same way.

- The corresponding header is the one the file implements,
  or in a test, the header under test.
- Internal headers are the project's other headers,
  also when included with angle brackets, as in `<myproject/config.hpp>`.
- C standard headers, such as `<cstdio>` and `<string.h>`,
  go with the C++ standard libraries.
- System libraries are those of POSIX and the operating system,
  such as `<unistd.h>` and `<windows.h>`.
- A header goes by what the file uses it for:
  a C standard header included for POSIX or operating system functions,
  such as `<signal.h>` for `sigaction`, goes with the system libraries.

```cpp
// Corresponding header.
#include "map.hpp"

// Internal headers.
#include "cell.hpp"

// External dependencies.
#include <SDL3/SDL.h>

// C++ standard libraries.
#include <optional>
#include <vector>

// System libraries.
#include <sys/inotify.h>
```

## Naming

Name functions and methods in `snake_case`.
End data members declared directly in a class's `private:` section
with an underscore, static constants included,
as in `terrain_` and `max_size_`.

## Return Types

Use trailing return types in function declarations and definitions,
`void` included, but not in function types such as `std::function<void()>`.
Lambdas need one only where deduction fails or gives the wrong type.

```cpp
auto parse(std::string_view text) -> Map;
auto run() -> void;
```

## Logical Operators

Prefer keyword operators over symbolic equivalents.

| Prefer | Over |
|--------|-------|
| `and` | `&&` |
| `or` | `\|\|` |
| `not` | `!` |

```cpp
// Preferred.
if (is_ready and not is_locked) { ... }

// Avoid.
if (is_ready && !is_locked) { ... }
```

## Class Design

Prioritise in this order:

1. **Separation of responsibilities.**
   Each class should own one coherent concern.
1. **Ease of reasoning.**
   Prefer designs where behaviour is predictable
   and state is easy to follow.

Avoid combining unrelated concerns in a single class for convenience.
Prefer composition or separate types over bloated interfaces.

Within each access section of a class or struct,
declare member functions in alphabetical order by name.
Constructors, assignment operators and the destructor come first,
and overloads stay together.
When adding a member function to a section that is not sorted,
place it where it sorts, without reordering the rest.

## Inline vs. Translation Units

Prefer implementing functions in `.cpp` translation units
rather than marking them `inline` in headers.
Reserve `inline` for cases where it is semantically required:
header-only libraries, templates, or `constexpr` functions.

## Build System

Prefer **CMake**.
It is the industry standard for C++ projects
and maximises portability and IDE integration.

## Testing Framework

Prefer **Catch2**.
It is the industry standard for modern C++ unit and integration testing.
