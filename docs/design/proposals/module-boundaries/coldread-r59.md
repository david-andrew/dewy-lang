# Cold read r59: module boundary spellings

Brief given to each reader:

> You are helping test whether spellings in a programming language are self-explanatory. Answer from the spellings alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.
> 
> Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Each source file is a module. `from p"a.dewy" import X` brings name `X` from file a.dewy into the current file. Words starting with `$` are compiler directives that modify the declaration or statement after them. `const X = 10` declares a constant.
> 
> Each entry is one line of code in some file `b.dewy` (or, for the third group, in the program's main file, where `config` is an imported module). For each, say what it does differently from the plain form (plain `from p"a.dewy" import X`, plain `const X = 10`, or plain assignment), especially who can see or change the name.
> 
> For each entry in the names file named in your task, write one line to the output file named in your task:
> `entry | what it does, one sentence | confidence 1-5`
> 
> Guess even when unsure. Don't revise earlier guesses after seeing later entries. Write only your output file; change nothing else. Your final message: the output path.

## Reader 1

```
$build_flag const X = 10 | Declares a constant whose value can be set by a build flag when compiling. | 2
$config config.X = 20 | Sets config X to 20 as a compile-time configuration value. | 2
$config const X = 10 | Declares a constant that is a configuration value which can be set from outside. | 2
$expose from p"a.dewy" import X | Imports X and exposes it to modules that import this file. | 4
$flag config.X = 20 | Marks the config setting X as a build flag that is set at build time rather than changed in code at runtime. | 2
$flag const X = 10 | Declares a constant that is a flag, set at build time and visible to the build. | 2
$folder_only const X = 10 | Makes X a constant visible only to files in the same folder. | 3
$forward from p"a.dewy" import X | Passes X on to modules that import this file, so they get X through it. | 3
$internal const X = 10 | Makes X a constant private to this file, so no other module can see or use it. | 4
$lib_only const X = 10 | Makes X a constant visible only to library code, not the main program. | 3
$library_only const X = 10 | Makes X a constant usable only from library code, not from program code. | 3
$option const X = 10 | Declares a constant that users can set as an option, overriding the default value. | 2
$overridable const X = 10 | Declares a constant that importers can override with their own value. | 4
$override config.X = 20 | Overrides the existing config value of X with 20, replacing a default set elsewhere. | 3
$package const X = 10 | Makes X a constant visible across the whole package, not just this file. | 3
$package_only const X = 10 | Makes X a constant visible only inside the same package, not to outside importers. | 3
$program config.X = 20 | Sets config X to 20 for the whole program, changing it across all modules. | 2
$program const X = 10 | Makes X a constant visible throughout the whole program. | 3
$public from p"a.dewy" import X | Imports X and makes it public, so modules importing this file can use X. | 4
$reexport from p"a.dewy" import X | Imports X and re-exports it, so modules importing this file also get X. | 4
$set config.X = 20 | Sets the config value X to 20 as a compile-time setting, not a plain runtime assignment. | 2
$setting config.X = 20 | Sets the config setting X to 20 and marks it as a configurable setting. | 2
$setting const X = 10 | Declares a constant that is a configurable setting, changeable through configuration. | 2
$shared const X = 10 | Declares a constant shared across modules and threads, visible to everything that uses it. | 2
export from p"a.dewy" import X | Imports X from a.dewy and re-exports it so importers of b.dewy can use X. | 3
from p"a.dewy" export X | Imports X from a.dewy and exports it from this file so importers of b.dewy can see it. | 3
pub from p"a.dewy" import X | Imports X and makes it public, so files that import b.dewy get X too. | 4
reexport from p"a.dewy" import X | Imports X and also re-exports it, so modules that import this file can see X too. | 4
```

## Reader 2

```
$build_flag const X = 10 | X is a constant that acts as a build-time flag that can be set by the build configuration. | 3
$config config.X = 20 | Assigns X in the config module as a configuration setting from the main program, overriding its default. | 3
$config const X = 10 | X is a constant that is a configuration value, which the main program can set or override. | 4
$expose from p"a.dewy" import X | Imports X from a.dewy and exposes it to modules that import b.dewy (re-export). | 4
$flag config.X = 20 | Sets X in the config module as a flag, a build/compile-time setting from the main program that overrides the default value. | 3
$flag const X = 10 | X is a constant declared as a flag, a switch that the main program or build can set. | 3
$folder_only const X = 10 | X is a constant visible only to files in the same folder as b.dewy. | 5
$forward from p"a.dewy" import X | Imports X from a.dewy and forwards it to modules that import b.dewy (re-export). | 4
$internal const X = 10 | X is a constant internal to the module/package, not visible to outside importers. | 4
$lib_only const X = 10 | X is a constant visible only to library code (other modules in the library), not to programs importing the library. | 3
$library_only const X = 10 | X is a constant usable only within the library, not exposed to programs using it. | 5
$option const X = 10 | X is a constant that is a configurable option, whose default 10 can be changed by the user or main program. | 3
$overridable const X = 10 | X is a constant whose value 10 is a default that other code (e.g. the main program) may override. | 5
$override config.X = 20 | The main program overrides config's X with 20, replacing the default value the library declared. | 5
$package const X = 10 | X is a constant visible within the whole package (all files in the package) but not outside it. | 4
$package_only const X = 10 | X is a constant visible only inside the same package, hidden from outside code. | 5
$program config.X = 20 | The main program sets config's X to 20, a program-level setting that overrides the library's value. | 3
$program const X = 10 | X is a constant owned by the program (main program only), not visible to library modules. | 3
$public from p"a.dewy" import X | Imports X and makes it publicly visible to anyone who imports b.dewy (re-export). | 4
$reexport from p"a.dewy" import X | Imports X from a.dewy and re-exports it so importers of b.dewy also get X. | 5
$set config.X = 20 | Sets the X setting in the config module to 20 from the main program, changing the configuration value. | 4
$setting config.X = 20 | The main program sets config's X setting to 20, overriding the default. | 4
$setting const X = 10 | X is a constant declared as a setting, with default 10 that users or the main program can change. | 4
$shared const X = 10 | X is a constant visible to and shared among other modules or files, not private to b.dewy. | 3
export from p"a.dewy" import X | Imports X from a.dewy and makes it publicly available from b.dewy to importers. | 4
from p"a.dewy" export X | Brings X from a.dewy and exports it onward, so importers of b.dewy see X (a re-export). | 4
pub from p"a.dewy" import X | Imports X from a.dewy and makes the import public, so importers of b.dewy can access X too. | 4
reexport from p"a.dewy" import X | Imports X from a.dewy and also re-exports it so modules importing b.dewy can see X too. | 5
```

## Reader 3

```
$build_flag const X = 10 | Declares X as a compile-time flag with default 10 whose value can be overridden by the build (command line or main file) | 4
$config config.X = 20 | Sets configuration value X in module config to 20 at compile time for the program | 3
$config const X = 10 | Declares X as a configuration value with default 10 that the program's main file or build can override at compile time | 4
$expose from p"a.dewy" import X | Imports X and exposes it to files that import b.dewy (a re-export) | 4
$flag config.X = 20 | Sets the build flag/option X declared in module config to 20 for this program, at compile time rather than as a runtime assignment | 3
$flag const X = 10 | Declares X as a build flag with default 10 that can be overridden from outside the file (build or main file) | 3
$folder_only const X = 10 | X can only be imported by files in the same folder as b.dewy; files elsewhere cannot see it | 4
$forward from p"a.dewy" import X | Forwards X from a.dewy through b.dewy, so importers of b can get X from it (a re-export) | 3
$internal const X = 10 | X is visible only within the current package/library (or possibly only this file) and hidden from outside users | 4
$lib_only const X = 10 | X is visible only inside the library containing b.dewy, not to code that uses the library | 4
$library_only const X = 10 | X is visible only inside the library that b.dewy belongs to, not to programs that use the library | 4
$option const X = 10 | Declares X as a configurable option with default 10 that whoever builds or imports the module may set to a different value before compilation; anyone can read it | 3
$overridable const X = 10 | X has default 10 but importers (e.g. the main file) are allowed to override its value at compile time | 4
$override config.X = 20 | Overrides the default value of config's X with 20 at compile time, for all code that reads it | 5
$package const X = 10 | X is visible only within the package containing b.dewy, not to outside code that imports the package | 3
$package_only const X = 10 | X can be imported only by files in the same package; code outside the package cannot see it | 5
$program config.X = 20 | Sets config.X to 20 program-wide, so every module in the program sees 20 instead of the default | 2
$program const X = 10 | X is a single program-wide constant, visible to (or shared across) the whole program rather than just this file; possibly settable only by the main program | 2
$public from p"a.dewy" import X | Imports X and makes it publicly visible from b.dewy, so importers of b can import X from it | 4
$reexport from p"a.dewy" import X | Imports X from a.dewy and re-exports it so other files can import X from b.dewy | 5
$set config.X = 20 | Sets the config module's overridable setting X to 20 at compile time for the whole program | 3
$setting config.X = 20 | Assigns the compile-time setting X of module config to 20 for this program | 3
$setting const X = 10 | Declares X as a setting with default 10 that the program using this module can change at compile time | 4
$shared const X = 10 | X is one shared instance visible across all modules (or threads) of the program, rather than private or per-importer | 2
export from p"a.dewy" import X | Imports X from a.dewy and exports it from b.dewy so others can import it from b | 5
from p"a.dewy" export X | Re-exports X from a.dewy through b.dewy so others can import it from b, probably without binding X for use inside b itself | 4
pub from p"a.dewy" import X | Imports X and makes it public, so files importing b.dewy can also get X from it (a re-export) | 4
reexport from p"a.dewy" import X | Imports X from a.dewy and also makes it importable from b.dewy by other files, as if b defined it | 5
```

