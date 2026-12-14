// Exercise the real debug build/discovery process behind the VS Code API boundary.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const [extension, compiler, directory] = process.argv.slice(2);
const { splitArguments } = require(path.join(path.dirname(extension), 'extension.js'));
// Discovery must not find a compiler installed on this machine: only the configured one.
process.env.HOME = process.env.USERPROFILE = directory;
process.env.PATH = (process.env.PATH || '').split(path.delimiter)
    .filter((d) => !['dewy-core', 'dewy-core.exe', 'dewy-core.cmd'].some((n) => fs.existsSync(path.join(d, n))))
    .join(path.delimiter);
const source = path.join(directory, 'source with spaces.dewy');
const compilerLink = path.join(directory, 'compiler with spaces');
fs.symlinkSync(compiler, compilerLink);
fs.writeFileSync(source, 'main=()=>unknown_on_disk');
let body = 'main=():>void=>exit(42)';
let setting = compilerLink;
let save = true;
let installed = true;
let choice;
// What installing CodeLLDB does, and the download its first activation starts.
let install;
let download;
let factory;
const providers = [];
const commands = new Map();
const errors = [];
const offers = [];
const log = [];
const starts = [];
const executed = [];
const disposable = { dispose() {} };
const folder = { uri: { scheme: 'file', fsPath: directory } };
const document = { languageId: 'dewy', uri: { scheme: 'file', fsPath: source } };
// CodeLLDB as installed: an adapter that writes down what it is sent.
const extensions = path.join(directory, 'extensions');
const lldb = path.join(extensions, 'vadimcn.vscode-lldb-1.2.3-universal');
const addAdapter = (copy) => {
    fs.mkdirSync(path.join(copy, 'adapter'), { recursive: true });
    fs.writeFileSync(path.join(copy, 'package.json'), '{"config": {"platformPackages": {}}}');
    fs.writeFileSync(path.join(copy, 'adapter', 'codelldb'), `#!${process.execPath}
let input = '';
const send = (m) => { const s = JSON.stringify(m); process.stdout.write('Content-Length: ' + Buffer.byteLength(s) + '\\r\\n\\r\\n' + s); };
process.stdin.on('data', (d) => {
    input += d;
    for (;;) {
        const end = input.indexOf('\\r\\n\\r\\n');
        if (end < 0) return;
        const n = parseInt(input.slice(16, end), 10);
        if (input.length < end + 4 + n) return;
        const m = JSON.parse(input.slice(end + 4, end + 4 + n));
        input = input.slice(end + 4 + n);
        require('fs').appendFileSync(${JSON.stringify(path.join(directory, 'sent'))}, JSON.stringify(m) + '\\n');
        send({ type: 'response', request_seq: m.seq, command: m.command, success: true, body: { echoed: m.arguments } });
    }
});
`, { mode: 0o755 });
};
addAdapter(lldb);
const vscode = {
    EventEmitter: class {
        constructor() { this.event = (fn) => { this.fn = fn; return disposable; }; }
        fire(message) { this.fn?.(message); }
    },
    DebugAdapterInlineImplementation: class { constructor(adapter) { this.adapter = adapter; } },
    ProgressLocation: { Notification: 15 },
    window: {
        activeTextEditor: { document },
        createOutputChannel: () => ({ ...disposable, append: (s) => log.push(s), appendLine: (s) => log.push(s), show() {} }),
        showErrorMessage: (s) => { errors.push(s); return Promise.resolve(undefined); },
        showInformationMessage: (s) => { offers.push(s); return Promise.resolve(choice); },
        withProgress: (_options, run) => run({ report() {} }, { isCancellationRequested: false }),
    },
    workspace: {
        isTrusted: false,
        getConfiguration: () => ({ get: () => setting }),
        getWorkspaceFolder: () => folder,
        saveAll: async (includeUntitled) => {
            assert.equal(includeUntitled, false);
            if (save) fs.writeFileSync(source, body);
            return save;
        },
    },
    extensions: { getExtension: () => installed ? { extensionPath: lldb, activate: async () => download?.() } : undefined },
    commands: {
        registerCommand: (name, fn) => { commands.set(name, fn); return disposable; },
        executeCommand: async (...args) => {
            executed.push(args);
            if (args[0] === 'workbench.extensions.installExtension') { installed = true; install?.(); }
        },
    },
    DebugConfigurationProviderTriggerKind: { Initial: 1, Dynamic: 2 },
    debug: {
        registerDebugConfigurationProvider: (type, p, kind) => { assert.equal(type, 'dewy-core'); providers.push([p, kind]); return disposable; },
        registerDebugAdapterDescriptorFactory: (type, f) => { assert.equal(type, 'dewy-core'); factory = f; return disposable; },
        startDebugging: async (f, config) => { starts.push({ f, config }); return true; },
    },
};
const context = { subscriptions: [], extensionPath: path.join(extensions, 'redfoxlabs.dewy-0.0.0') };
const config = { type: 'dewy-core', request: 'launch', name: 'test', program: source,
    args: '"two words" \'\' \'$literal\'', env: { GREETING: 'hello' } };
// As VS Code resolves one: every provider registered for the type in turn, each given the last's.
const resolve = async (c = config) => {
    for (const method of ['resolveDebugConfiguration', 'resolveDebugConfigurationWithSubstitutedVariables']) {
        for (const [p] of providers) if (c && p[method]) c = await p[method](folder, c);
    }
    return c;
};
const directories = () => fs.readdirSync(process.env.TMPDIR).sort();
(async () => {
    try {
        require(extension).activate(context, vscode, splitArguments);
        assert.equal(await resolve(), undefined);
        assert.match(errors.at(-1), /Trust/);
        vscode.workspace.isTrusted = true;
        setting = '';
        assert.equal(await resolve(), undefined);
        assert.match(errors.at(-1), /core.path/);
        setting = compilerLink;
        // With no CodeLLDB at all, one click installs it and the same start goes on.
        installed = false;
        fs.renameSync(lldb, `${lldb}.away`);
        assert.equal(await resolve(), undefined);
        assert.match(offers.at(-1), /CodeLLDB/);
        assert.deepEqual(directories(), []);
        choice = 'Install CodeLLDB';
        install = () => fs.renameSync(`${lldb}.away`, lldb);
        // Its own download is still to come, and lands in a directory beside the one the window
        // loaded it from (VSCodium): the start waits for it. (Both follow from what the provider
        // does, so they come after its first look however long its build takes.)
        let downloaded = false;
        download = () => setTimeout(() => {
            const copy = path.join(extensions, 'vadimcn.vscode-lldb-1.2.3');
            addAdapter(copy);
            fs.writeFileSync(path.join(copy, 'platform.ok'), '');
            downloaded = true;
        }, 100);
        const waited = await resolve();
        assert(waited, errors.join('\n'));
        assert(downloaded, 'the start did not wait for the download');
        assert.deepEqual(executed.at(-1), ['workbench.extensions.installExtension', 'vadimcn.vscode-lldb']);
        assert.equal(await resolve({ ...config, args: '"unclosed' }), undefined);
        assert.match(errors.at(-1), /unbalanced/);
        save = false;
        log.length = 0;
        assert.equal(await resolve(), undefined);
        assert(!log.some((line) => line.startsWith('Building')));
        save = true;
        // The configuration a session gets: still Dewy's, so starting it again builds again.
        const resolved = await resolve();
        assert(resolved, log.join(''));
        assert.equal(resolved.type, 'dewy-core');
        assert.equal(resolved.program, source);
        assert.deepEqual(resolved.args, ['two words', '', '$literal']);
        assert.deepEqual(resolved.env, { GREETING: 'hello' });
        assert.equal(resolved.cwd, directory);
        // Its adapter launches the program just built.
        const launch = async (c) => {
            const { adapter } = await factory.createDebugAdapterDescriptor({ configuration: c });
            // (the runner's time limit bounds an adapter that never answers)
            const answer = new Promise((answered) => adapter.onDidSendMessage(answered));
            adapter.handleMessage({ seq: 1, type: 'request', command: 'launch', arguments: c });
            return { adapter, launched: (await answer).body.echoed };
        };
        const before = directories().length;
        const first = await launch(resolved);
        assert.equal(directories().length, before, 'the first start built twice');
        assert.equal(first.launched.type, 'lldb');
        assert.deepEqual(first.launched.args, ['two words', '', '$literal']);
        assert(first.launched.initCommands.some((line) => line.includes('dewy_lldb.py')));
        assert.equal(cp.spawnSync(first.launched.program).status, 42);
        // Restarting it: the source as it is now, in a program of its own.
        body = 'main=():>void=>exit(43)';
        const again = await launch(resolved);
        assert.notEqual(again.launched.program, first.launched.program);
        assert.equal(cp.spawnSync(again.launched.program).status, 43);
        assert.equal(cp.spawnSync(first.launched.program).status, 42);
        first.adapter.dispose();
        assert(!fs.existsSync(first.launched.program));
        assert(fs.existsSync(again.launched.program));
        // The library override of a development launcher brings its own printers.
        const lib = cp.execFileSync(compiler, ['--print-lib'], { encoding: 'utf8' }).trim();
        fs.symlinkSync(lib, path.join(directory, 'runtime files'));
        process.env.DEWY_CORE_LIB = 'runtime files';
        const other = await launch(await resolve());
        assert(other.launched.initCommands.some((line) => line.includes('runtime files')));
        other.adapter.dispose();
        again.adapter.dispose();
        body = 'main=()=>unknown_in_debug_build';
        assert.equal(await resolve(), undefined);
        assert.match(errors.at(-1), /does not build/);
        assert.match(log.join(''), /unknown_in_debug_build/);
        await assert.rejects(launch(resolved), /does not build/);
        body = 'main=():>void=>exit(42)';
        // What F5 means: the file, or the program that imports it when it is a module.
        const provider = providers[0][0];
        assert.equal(provider.provideDebugConfigurations()[0].program, '${file}');
        assert.equal(provider.resolveDebugConfiguration(folder, {}).program, source);
        assert.equal(provider.resolveDebugConfiguration(folder, { noDebug: true }).noDebug, true);
        fs.writeFileSync(source, 'from p"module.dewy" import value\nmain = () => {}\n');
        const module = path.join(directory, 'module.dewy');
        fs.writeFileSync(module, 'value = 3\n');
        document.uri = { scheme: 'file', fsPath: module };
        assert.equal(provider.resolveDebugConfiguration(folder, {}).program, source);
        document.uri = { scheme: 'file', fsPath: source };
        await commands.get('dewy.core.debug')();
        assert.equal(starts[0].config.program, source);
        assert.equal(starts[0].f, folder);
        for (const item of context.subscriptions.reverse()) item.dispose();
        assert.deepEqual(directories(), []);
        console.log('debug builds, arguments, failures and cleanup passed');
    } finally {
        for (const item of context.subscriptions) item.dispose();
    }
})().catch((error) => { console.error(error); process.exitCode = 1; });
