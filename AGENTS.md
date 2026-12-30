# Writing Syndrom: a card for an AI assistant

Syndrom is a compiled, statically typed language with no garbage collector. Files end in `.synd`. You have not seen it before, so write only what this page shows, and check the code with `synd check`: the errors say what to write instead.

## Rules of the text

- Indent with **one Tab per level**. Spaces at the start of a line are an error.
- A program starts at `main`. A short file may have no `main`: its code stands at the edge and runs from top to bottom. Comments begin with `//`.
- A function is called **without parentheses or commas**, and a call inside a bigger expression goes in parentheses, except beside `and`, `or` and `!`: `if n > 0 and is_ready n`. No `->` means nothing comes back.

```synd
fn damage base(int) isCrit(bool) false -> int
	if isCrit
		ret base * 2
	ret base

main
	print (damage 10) (damage 10 isCrit: true)
```
Prints: `10 20`.

## Variables, numbers, strings

- `x 5` declares, `x = 6` changes. There is no `let`. A type goes in parentheses: `speed(float) 1.5`. A constant is `LIMIT:const 10`.
- Booleans are `true`, `false`, `!x`, `and`, `or`.
- `{expression}` inside a string puts a value in. A literal brace is `{{`.
- Money is `decimal`, not `float`: `price(decimal) 19.90`, `price * 3`, `price round 2`, `"4.50" to_decimal or 0`.
- Integer division drops the rest. Overflow and division by zero stop the program.
- A method of a literal needs parentheses: `("to be").words`, not `"to be".words`.
- From the keyboard: `name input "Name: "`, `age(int)<1..120> input "Age: "` (asked again until it fits). Random: `rand (1..6)`, `rand_float`.

```synd
main
	hp 100
	hp -= 30
	speed(float) 2.5
	name "syndrom"
	print "{hp} {speed} {hp > 0} {name.upper} {name.len} [{speed:>6,.2}]"
	text "to be"
	print ((text.words) join "+")
```
Prints: `70 2.5 true SYNDROM 7 [  2.50]`, `to+be`.

## Lists, maps, sets

```synd
main
	xs [5, 3, 8]
	xs add 1
	xs sort
	print xs xs.len xs.sum
	print (xs.0 or 0) (xs.9 or -1)
	ages ["Ann" -> 7]
	ages."Bob" = 5
	ages."Ann" += 1
	for name, age in ages
		print "{name}: {age}"
	seen(set<int>)
	seen add 4
	print (seen has 4) (8 in xs)
	for i in 0..(xs.len - 1)
		xs.(i) *= 10
	print xs
	print (xs | filter <x % 2 == 0> | map (fn x(int) => x + 1))
```
Prints: `[1, 3, 5, 8] 4 17`, `1 -1`, `Ann: 8`, `Bob: 5`, `true true`, `[10, 30, 50, 80]`, `[11, 31, 51, 81]`.

`xs.0` and `ages."Ann"` give an `option`, so say what happens when there is nothing: `or`, `if :x`, `match`. An index held in a variable is written `xs.(i)`, and writing there needs a proof that `i` fits, as in the loop above; elsewhere use `xs.set_at:safe`.

## if, match, loops

```synd
main
	for n in 1..5
		if n % 2 == 0
			next
		elif n == 5
			break
		print n
	left 3
	while left > 0
		left -= 1
	kind match 6
		6, 7 -> "weekend"
		1..5 -> "work"
		_ -> "no such day"
	print kind ("yes" if left == 0 else "no")
```

Prints: `1`, `3`, `weekend yes`.

A range includes both ends. `for n in 0..20 step 10` skips, `(0..3).reverse` counts down, `loop` repeats until `break`.

## Structs, enums, methods

What stands in `impl Hero` is called with a dot; without `self` it is `Hero.make`. `trait Name` and `impl Name for Hero` are for what several types can do; a function of a `trait` may have a body, for the types that write none. `fn + self other(Vec) -> Vec` in `impl` gives a type its `+` (also `- * / %`), `get` and `set` give `grid.(x, y)`; `==` and `<` come from `Eq` and `Ord`.

```synd
struct Hero
	name(str)
	hp(int)<0..100> 100

impl Hero
	fn speak self:ref -> str
		ret "{self.name}: {self.hp}"

	fn hurt self:mut amount(int)
		self.hp = (self.hp - amount) max 0

enum Move
	Step dx(int)
	Wait

fn heal hero(Hero):mut
	hero.hp = 100

fn describe move(Move) -> str
	match move
		Move.Step dx -> ret "step {dx}"
		Move.Wait -> ret "wait"

main
	hero Hero "Lyra"
	heal hero:mut
	hero:mut.hurt 25
	print hero
	print hero.speak (describe (Move.Step 2)) (describe Move.Wait)
```
Prints: `Hero(name: "Lyra", hp: 75)`, `Lyra: 75 step 2 wait`.

`print` and `{…}` show a value of any type; `impl Display for Hero` changes how. `<0..100>` is a bound the value never leaves. `struct Grid<N>` with `cells(array<int, N>)` takes a size: `Grid<16>`, `Grid<SIDE>`; inside `N` is a number. `std/mem` has `mem.Pool<Enemy>` (`add` gives an `Id`, `get id` an option) and `mem.Arena` (`put`, `reset`) for games, `std/simd` has `f32x4`. `hero with hp: 40` is a changed copy.

`fn evens limit(int) -> gen<int>` with `yield n` in it gives values one by one: `for n in evens 10`, `(evens 10).to_list`. One that looks at a parameter says so: `-> gen<ref Enemy>:ref<self>`.

## Errors

A function that can fail is `fn:safe`, and every call of it says `:safe` (handle it here) or `:pass` (hand it to the caller, only inside `fn:safe`). `fail` makes the error.

```synd
fn:safe parse_age text(str) -> int
	age text.to_int:pass
	if age < 0
		fail Error "age" "age cannot be negative"
	ret age

main
	print (parse_age:safe "42" or 0)
	match parse_age:safe "-5"
		ok age -> print age
		err why -> print "error: {why}"
	text "x"
	size text.to_int:safe
		on_fail _
			recover 0
	print size
```
Prints: `42`, `error: age cannot be negative`, `0`.

There are no exceptions. After `or` you may also leave: `name names.0 or ret`, `job jobs.pop or break`.

## Who owns a value

Every value has one owner. Text, lists and structs are lent for reading unless a marker says otherwise, **on the parameter and in the call**: `:mut` may change it, `:own` takes it for good. `clone` makes a copy. A value given with `:own` cannot be used again.

```synd
fn put bag(list<str>):mut item(str):own
	bag add item:own

fn weigh bag(list<str>):own -> int
	ret bag.len

main
	bag ["sword"]
	rope "rope"
	put bag:mut rope:own
	spare bag clone
	print (weigh bag:own)
	print spare
```
Prints: `2`, `[sword, rope]`.

To store a lent value, store a copy: `list add (item clone)`. `defer print "bye"` runs when the block ends, however it ends.

## Tasks

```synd
fn square n(int) -> int
	sleep 10
	ret n * n

main
	job task square 3
	numbers chan<int> 2
	task
		for n in 1..3
			numbers send:pass n
		numbers close
	for n in numbers
		print n
	print (await job or 0)
```

Prints: `1`, `2`, `3`, `9`.

A task ends with the function that started it, so keep the job and `await` it there. `task:parallel` runs on another core, `numbers map_parallel slow` uses them all; share data with `chan`, `mutex`, `atomic`. `every 5_s` repeats the block under it.

## Files and JSON

```synd
use std/json

struct:json Settings
	volume(int) 50
	theme(str) "dark"

main
	text to_json:safe (Settings 80 "light") or ""
	write_file:safe "settings.json" text
		on_fail err
			print err
	again Settings:from_json:safe (read_file:safe "settings.json" or "") or (Settings)
	print again
```
Prints: `Settings(volume: 80, theme: "light")`.

`read_lines:safe`, `append_file:safe` are built in too; `use std/fs` has folders and `fs.remove:safe`. JSON and `.synx` files need a struct marked `:json` or `:synx`.

## A server

```synd check
use std/net

struct:json Note
	text(str)

main
	server 8080
		route get "/hello/{{name}}" req
			name req.params.("name") or "friend"
			ret "Hello, {name}!"
		route post "/notes" req
			note Note:from_json:pass req.body
			ret json_response note 201
```

`Ctrl+C` stops it and the code after the block runs. For a window and a game use `std/gpu`, for buttons and fields `std/ui` (both on Windows and Linux).

## Tests

Tests stand next to the code; `synd test` runs all of them. `assert a == b` shows both sides when it does not hold; a message may follow after a comma. A test with parameters runs 200 times with different values.

```synd test
test "doubles are even" n(int)<0..1000>
	assert (n * 2) % 2 == 0, "{n} doubled is odd"
```

To look at values while you search for a mistake write `dbg hp (x + 1)`: it prints `hp = 5, x + 1 = 3 (main.synd:12)` to stderr. Remove it afterwards.

## Projects and packages

A project is a folder with `project.synx`; the code is in `src/main.synd` (a library: `src/lib.synd`). `use game/hero` opens `game/hero.synd` from that folder, and `fn:pub` opens a function to other files, called `hero.name`.

`synd add @syndrom/semver` writes the package into `deps` of `project.synx`, then:

```synd
use pkg/semver

main
	print (semver.is_version "1.4.0") (semver.suits:safe "1.4.0" "^1.2.0" or false)
```
Prints: `true true`.

## The synd command

| Command | Does |
|---|---|
| `synd new <name> [--template console\|game\|server\|window\|library]` | a new project |
| `synd run`, `synd build [--release]` | run, make a program |
| `synd check` | errors and warnings only |
| `synd test`, `synd fmt`, `synd lint` | tests, one code style, suspicious places |
| `synd add`, `synd remove`, `synd install`, `synd publish --dry-run` | packages |
| `synd bind x.h --lib x.dll` | the `extern "c"` module of a C library |
| `synd doc std/fs`, `synd doc list` | help on a module or a type |

## What does not exist here

| You may write (Python, Rust, C++) | Write |
|---|---|
| `f(a, b)`, `x.push(1)` | `f a b`, `x add 1` |
| `x = 5` for a new variable, `let`, `auto` | `x 5` |
| `def`, `function`, `-> None` | `fn name a(int) -> int`, no `->` when nothing comes back |
| `return`, `continue`, `else if`, `switch` | `ret`, `next`, `elif`, `match` |
| `None`, `null`, `not` | `none` and `some x` of `option<T>`, `!` |
| `range(10)`, `for (i = 0; …)` | `for i in 0..9` |
| `len(xs)`, `str(n)`, `f"{n}"` | `xs.len`, `"{n}"` |
| `xs[i]`, `{"a": 1}` | `xs.(i)`, `["a" -> 1]` |
| `try`/`except`, `throw`, `?` | `:safe`, `:pass`, `on_fail`, `or`, `fail` |
| `class`, inheritance | `struct`, `impl`, `trait` |
| `&x`, `&mut x`, `std::move` | nothing, `x:mut`, `x:own` |
| `lambda x: x * 2`, `\|x\| x * 2` | `fn x => x * 2` in a call, `fn x(int) => x * 2` in a variable |
| `a ? b : c` | `b if a else c` |
| `async`/`await`, threads | `job task f x`, `await job` |
| `x ** 2`, `"-" * 20` | `x pow 2`, `"-".repeat 20` |
| global variables, `new`, `delete`, `null` pointers | parameters, `Type a b`, nothing |
