// Debugging a Dewy file: F5 builds it with variable information and runs it under CodeLLDB's
// adapter, through Dewy's own (core-adapter.js). Nothing needs setting up: no launch.json, and
// the debugger, should it not be here yet, is fetched while F5 waits.
const cp = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { promisify } = require('node:util');
const run = promisify(cp.execFile);
const lldbExtension = 'vadimcn.vscode-lldb';
const { compilerFor, processCommand, missing } = require('./compiler');
const { DewyAdapter, adapterIn } = require('./core-adapter');
const execFile = (command, args, options) => run(...processCommand(command, args, options));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function activate(context, vscode, splitArguments) {
    const output = vscode.window.createOutputChannel('Dewy Debug');
    const builds = new Set();          // directories
    const ready = new Map();           // configurations just built, by their `build` mark
    let marks = 0;
    const removeBuild = (directory) => {
        if (!builds.delete(directory)) return;
        try { fs.rmSync(directory, { recursive: true, force: true }); } catch { /* still in use */ }
    };
    const configuration = (program) => ({
        type: 'dewy-core', request: 'launch', name: `Dewy: ${path.basename(program)}`, program,
    });

    // CodeLLDB's adapter, once it is here. Installing Dewy installs CodeLLDB, whose own part for
    // this platform downloads when the editor next starts: the first F5 may be before that ends.
    const engine = async () => {
        // (its download can land in a directory beside the one this window loaded it from, and a
        // newer version in another, which the window knows only after a reload: any copy will do)
        const find = () => {
            const extension = vscode.extensions.getExtension(lldbExtension);
            const places = new Set([extension?.extensionPath, context.extensionPath].filter(Boolean).map((place) => path.dirname(place)));
            const copies = extension ? [extension.extensionPath] : [];
            for (const place of places) {
                try {
                    copies.push(...fs.readdirSync(place).filter((name) => name.startsWith(`${lldbExtension}-`))
                        .sort((a, b) => b.localeCompare(a, undefined, { numeric: true })).map((name) => path.join(place, name)));
                } catch { /* no such directory */ }
            }
            for (const copy of copies) {
                const adapter = adapterIn(copy);
                if (adapter) return adapter;
            }
            return null;
        };
        const found = find();
        if (found) return found;
        if (!vscode.extensions.getExtension(lldbExtension)) {
            const install = 'Install CodeLLDB';
            if (await vscode.window.showInformationMessage('Debugging Dewy uses the CodeLLDB extension.', install) !== install) return undefined;
        }
        return vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification, cancellable: true, title: 'Getting the debugger ready (the first time only)…',
        }, async (progress, token) => {
            if (!vscode.extensions.getExtension(lldbExtension)) {
                await vscode.commands.executeCommand('workbench.extensions.installExtension', lldbExtension);
            }
            // (activating it starts its download, if it has one to make)
            let started = false;
            for (let waited = 0; waited < 300; waited++) {
                if (token.isCancellationRequested) return undefined;
                const extension = vscode.extensions.getExtension(lldbExtension);
                if (extension && !started) {
                    started = true;
                    Promise.resolve(extension.activate()).catch(() => {});
                }
                const here = find();
                if (here) return here;
                await sleep(1000);
            }
            throw new Error('CodeLLDB, the debugger, did not finish downloading: check its message or the network, then press F5 again.');
        });
    };

    // Build the program of config: [binary, directory, the printers, the library].
    const build = async (config) => {
        if (!await vscode.workspace.saveAll(false)) return undefined;
        const { compiler, program, cwd } = config;
        const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'dewy-debug-'));
        builds.add(directory);
        try {
            const binary = path.join(directory, path.basename(program, '.dewy') + (process.platform === 'win32' ? '.exe' : ''));
            output.appendLine(`Building ${program} with variable information…`);
            const options = { cwd, timeout: 120000, maxBuffer: 8 * 1024 * 1024 };
            const built = await execFile(compiler, ['build', program, '-g', '-o', binary], options);
            output.append(built.stdout + built.stderr);
            // Ask the running compiler, so a development launcher and library
            // overrides resolve to the matching toolchain's formatters.
            const info = await execFile(compiler, ['--print-lib'], options);
            const lib = info.stdout.trim() && path.resolve(cwd, info.stdout.trim());
            const printers = path.join(lib, 'debug', 'dewy_lldb.py');
            if (!lib || !fs.existsSync(printers)) throw new Error('The toolchain has no LLDB value formatter.');
            return { binary, directory, printers, lib };
        } catch (error) {
            removeBuild(directory);
            throw error;
        }
    };
    // The program F5 means in a file: itself, unless it is a module (no `main` of its own) that a
    // program imports: the one last debugged, or else the only one beside it. Stopping in an
    // imported file shows it, and starting again from there is for the program.
    let last = null;
    const programOf = (file) => {
        const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } };
        const hasMain = (text) => /^main\s*=/m.test(text);
        const imports = (program, seen = new Set()) => {
            if (seen.has(program) || seen.size > 500) return seen;
            seen.add(program);
            for (const found of read(program).matchAll(/\bp"([^"@]+\.dewy)"/g)) imports(path.resolve(path.dirname(program), found[1]), seen);
            return seen;
        };
        if (hasMain(read(file))) return file;
        if (last && last !== file && imports(last).has(file)) return last;
        let beside = [];
        try { beside = fs.readdirSync(path.dirname(file)).filter((f) => f.endsWith('.dewy')).slice(0, 200); } catch { /* none */ }
        const programs = beside.map((f) => path.join(path.dirname(file), f)).filter((f) => f !== file && hasMain(read(f)) && imports(f).has(file));
        return programs.length === 1 ? programs[0] : file;
    };
    const failed = (error) => {
        output.appendLine(error.stderr || error.message);
        output.show(true);
        return error.stderr ? 'the program does not build: see Problems, or the Dewy Debug output.' : error.message;
    };

    const provider = {
        provideDebugConfigurations() { return [configuration('${file}')]; },
        resolveDebugConfiguration(_folder, config) {
            const editor = vscode.window.activeTextEditor;
            if (!config.type && !config.request && editor?.document.languageId === 'dewy') {
                // (what it has says how to run it: without debugging, as Ctrl+F5 does)
                return { ...config, ...configuration(programOf(editor.document.uri.fsPath)) };
            }
            return config;
        },
        async resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
            // (VS Code runs every provider of the type in turn: one already resolved stays so)
            if (config.type !== 'dewy-core' || config.build) return config;
            try {
                if (!vscode.workspace.isTrusted) throw new Error('Trust this workspace before debugging.');
                if (config.request !== 'launch') throw new Error('The core debugger supports launching a Dewy source file.');
                const compiler = compilerFor(vscode, folder?.uri);
                if (!compiler) throw new Error(missing);
                if (!config.program || !config.program.endsWith('.dewy')) throw new Error('The debug program must be a .dewy source file.');
                const args = typeof config.args === 'string' ? splitArguments(config.args) : (config.args || []);
                if (!Array.isArray(args) || args.some((arg) => typeof arg !== 'string')) throw new Error('Debug arguments must be strings.');
                const program = path.resolve(folder?.uri.fsPath || process.cwd(), config.program);
                const cwd = path.resolve(folder?.uri.fsPath || path.dirname(program), config.cwd || path.dirname(program));
                // (the program's output is in the terminal it runs in: the console stays back)
                const resolved = {
                    internalConsoleOptions: 'neverOpen', ...config, program, args, cwd, compiler, build: `${++marks}`,
                };
                const built = await build(resolved);
                if (!built) return undefined;
                if (!await engine()) { removeBuild(built.directory); return undefined; }
                ready.set(resolved.build, built);
                last = program;
                return resolved;
            } catch (error) {
                vscode.window.showErrorMessage(`Dewy: ${failed(error)}`);
                return undefined;
            }
        },
    };

    // A session's adapter. Starting the same session again builds again: its source may have
    // changed.
    const factory = {
        async createDebugAdapterDescriptor(session) {
            const config = session.configuration;
            let built = ready.get(config.build);
            ready.delete(config.build);
            const adapter = await engine();
            if (!adapter) throw new Error('debugging needs CodeLLDB');
            if (!built) {
                try { built = await build(config); } catch (error) { throw new Error(failed(error)); }
                if (!built) throw new Error('the files were not saved');
            }
            const events = new vscode.EventEmitter();
            const dewy = new DewyAdapter({ adapter, launch: built, send: (message) => events.fire(message) });
            return new vscode.DebugAdapterInlineImplementation({
                onDidSendMessage: events.event,
                handleMessage: (message) => dewy.handleMessage(message),
                dispose() { dewy.dispose(); removeBuild(built.directory); },
            });
        },
    };
    context.subscriptions.push(output,
        vscode.debug.registerDebugConfigurationProvider('dewy-core', provider),
        // So the Run and Debug menu offers the open file with no launch.json. It only provides:
        // a second registered resolver would be handed the first one's resolved configuration.
        ...(vscode.DebugConfigurationProviderTriggerKind
            ? [vscode.debug.registerDebugConfigurationProvider('dewy-core',
                { provideDebugConfigurations: () => provider.provideDebugConfigurations() },
                vscode.DebugConfigurationProviderTriggerKind.Dynamic)]
            : []),
        vscode.debug.registerDebugAdapterDescriptorFactory('dewy-core', factory),
        vscode.commands.registerCommand('dewy.core.debug', async (uri) => {
            // (a code lens names its file; the command palette means the active editor's)
            const document = uri?.fsPath ? { languageId: 'dewy', uri } : vscode.window.activeTextEditor?.document;
            if (!document || document.languageId !== 'dewy' || document.uri.scheme !== 'file') return;
            const folder = vscode.workspace.getWorkspaceFolder(document.uri);
            await vscode.debug.startDebugging(folder, configuration(document.uri.fsPath));
        }),
        { dispose() { for (const directory of [...builds]) removeBuild(directory); } },
    );
}

module.exports = { activate };
