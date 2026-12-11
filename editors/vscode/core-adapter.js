// The Dewy debug adapter: CodeLLDB's adapter, spoken to in Dewy's terms. It speaks the Debug
// Adapter Protocol on both sides and changes only what differs: expressions, conditions and
// values are Dewy's (lib/debug/dewy_lldb.py reads them), a panic stops as an error does, with
// its message, and what is the debugger's own (its console chatter, registers, the startup
// code) stays out of sight. No editor API is used here: core-debug.js hosts it in VS Code, and
// `node core-adapter.js DIRECTORY` speaks the protocol on standard input and output.
const cp = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const windows = process.platform === 'win32';

// CodeLLDB's own adapter in an installed copy of the extension, or null before its download
// for this platform is there (the Marketplace's copy fetches it when the editor starts).
function adapterIn(directory) {
    const binary = path.join(directory, 'adapter', windows ? 'codelldb.exe' : 'codelldb');
    const marked = !fs.existsSync(path.join(directory, 'package.json'))
        || !/"platformPackages"/.test(fs.readFileSync(path.join(directory, 'package.json'), 'utf8'))
        || fs.existsSync(path.join(directory, 'platform.ok'));
    return marked && fs.existsSync(binary) ? binary : null;
}

const typeNames = {
    'double': 'float64', 'float': 'float32', 'unsigned char': 'uint8', 'char': 'int8', 'signed char': 'int8',
    'short': 'int16', 'unsigned short': 'uint16', 'unsigned int': 'uint32', 'long': 'int64', 'long long': 'int64',
    'unsigned long': 'uint64', 'unsigned long long': 'uint64',
};
const typeName = (name) => name && name.replace(/^([a-z ]+?)(\[\d+\])?$/, (whole, base, count) => (typeNames[base] ? typeNames[base] + (count || '') : whole));
// What has nothing to open, whatever the debugger says.
const isLeaf = (type, value) => /^(string|int|bool|IntRange|rational.*|.*\?)$/.test(type || '') && !/^\[.*=/.test(value) && !/^\[(?!.*\.\.)/.test(value)
    || /^(none|\[\]|\[->\]|"|<function)/.test(value);
const hiddenName = (name) => name === '[raw]' || name.startsWith('$') || name.startsWith('__');
// A line that holds no code but closes what is open above it.
const closes = (text) => /^[\s})\]]*[})\]][\s})\]]*(#.*)?$/.test(text);

class DewyAdapter {
    // options: adapter (CodeLLDB's binary); send(message) to the editor; launch (what the launch
    // configuration leaves out: the binary, the printers, the library)
    constructor(options) {
        this.launch = options.launch || {};
        this.sendMessage = options.send;
        this.config = {};
        this.sequence = 1 << 20;
        this.waiting = new Map();      // requests of ours: what takes the answer
        this.pending = new Map();      // the editor's: how to change the answer
        this.functions = [];           // the editor's function breakpoints
        this.panics = true;
        this.stopped = null;           // what an exception stop was
        this.scopes = new Map();       // a variables reference -> what it is
        this.hidden = new Map();       // threads stopped in code the stack leaves out -> the frame it starts at
        this.input = Buffer.alloc(0);
        this.child = cp.spawn(options.adapter, ['--settings', JSON.stringify({ consoleMode: 'evaluate', showDisassembly: 'never' })],
            { stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true });
        this.child.stdout.on('data', (data) => this.receive(data));
        this.child.stdin.on('error', () => {});
        this.child.on('error', (error) => this.ended(`The debugger did not start: ${error.message}`));
        this.child.on('exit', () => this.ended());
    }

    // ---- the two streams
    write(message) {
        const body = Buffer.from(JSON.stringify(message));
        this.child.stdin.write(`Content-Length: ${body.length}\r\n\r\n`);
        this.child.stdin.write(body);
    }

    receive(data) {
        this.input = Buffer.concat([this.input, data]);
        for (;;) {
            const start = this.input.indexOf('Content-Length: ');
            const end = start < 0 ? -1 : this.input.indexOf('\r\n\r\n', start);
            if (end < 0) return;
            const length = parseInt(this.input.toString('latin1', start + 16, end), 10);
            if (this.input.length < end + 4 + length) return;
            const body = this.input.toString('utf8', end + 4, end + 4 + length);
            this.input = this.input.subarray(end + 4 + length);
            let message;
            try { message = JSON.parse(body); } catch { continue; }
            this.fromDebugger(message);
        }
    }

    ended(problem) {
        if (this.over) return;
        this.over = true;
        if (problem) this.event('output', { category: 'stderr', output: `${problem}\n` });
        for (const [, take] of this.waiting) take({ success: false, message: 'the debugger ended' });
        this.waiting.clear();
        this.event('terminated', {});
    }

    event(name, body) { this.sendMessage({ seq: 0, type: 'event', event: name, body }); }

    answer(request, body, failure) {
        this.sendMessage({
            seq: 0, type: 'response', request_seq: request.seq, command: request.command,
            success: !failure, ...(failure ? { message: failure } : {}), ...(body ? { body } : {}),
        });
    }

    // A request of ours to the debugger: its response.
    ask(command, args) {
        const seq = ++this.sequence;
        return new Promise((resolve) => {
            this.waiting.set(seq, resolve);
            this.write({ seq, type: 'request', command, arguments: args });
        });
    }

    // ---- from the editor
    handleMessage(message) {
        if (message.type !== 'request') { this.write(message); return; }
        const handler = this[`on_${message.command}`];
        if (!handler) { this.write(message); return; }
        Promise.resolve(handler.call(this, message, message.arguments || {})).catch((error) => {
            this.answer(message, undefined, error.message);
        });
    }

    // Send request on (its arguments changed) and its answer through change.
    pass(request, args, change) {
        if (change) this.pending.set(request.seq, change);
        this.write({ ...request, arguments: args });
    }

    on_initialize(request, args) {
        this.pass(request, { ...args, adapterID: 'lldb' }, (response) => {
            Object.assign(response.body || (response.body = {}), {
                exceptionBreakpointFilters: [{ filter: 'panic', label: 'Panics', description: 'Stop where the program panics', default: true }],
                supportsExceptionInfoRequest: true,
                // (the editor starts again by building again, with the edited source)
                supportsRestartRequest: false,
                supportsExceptionFilterOptions: false,
                supportsCompletionsRequest: false,
                supportsModulesRequest: false,
                supportsGotoTargetsRequest: false,
            });
        });
    }

    async on_launch(request, args) {
        args = { ...args, ...this.launch };
        this.config = args;
        const init = [];
        if (args.printers) init.push(`command script import ${JSON.stringify(args.printers)}`);
        this.source = args.program;
        // Use the same canonical path for the launch and the runtime's identity check.
        const binary = fs.realpathSync(args.binary);
        const env = { ...args.env, __DEWY_DEBUG_EXE: binary, __DEWY_DEBUG_SOURCE: args.program };
        this.pass(request, {
            type: 'lldb', request: 'launch', name: args.name, program: binary, args: args.args, cwd: args.cwd,
            env, initCommands: init, noDebug: args.noDebug,
            terminal: args.terminal || 'integrated',
        });
    }

    async on_setBreakpoints(request, args) {
        if (this.config.noDebug) {
            this.answer(request, { breakpoints: (args.breakpoints || []).map((b) => ({ verified: true, line: b.line })) });
            return;
        }
        const file = args.source?.path;
        let lines = [];
        try { lines = fs.readFileSync(file, 'utf8').split('\n'); } catch { /* not a file here */ }
        // A breakpoint on the `}` that ends a function which gives a value stops on that value
        // (the debugger would take the next code it finds: the function below's).
        const wanted = (args.breakpoints || []).map((b) => ({
            ...b,
            ...(b.condition ? { condition: `/py dewy_lldb.holds(${JSON.stringify(b.condition)})` } : {}),
            ...(b.logMessage ? { logMessage: b.logMessage.replace(/\{([^{}]*)\}/g, (_, e) => `{/py dewy_lldb.evaluate(${JSON.stringify(e)})}`) } : {}),
        }));
        const ask = async () => {
            const response = await this.ask('setBreakpoints', { ...args, breakpoints: wanted, lines: wanted.map((b) => b.line) });
            return response;
        };
        let response = await ask();
        if (response.success) {
            let moved = false;
            response.body.breakpoints.forEach((b, i) => {
                let line = wanted[i].line;
                if ((b.line && b.line === line) || !closes(lines[line - 1] || '')) return;
                while (line > 1 && (closes(lines[line - 1]) || /^\s*(#.*)?$/.test(lines[line - 1]))) line--;
                if (line !== wanted[i].line) { wanted[i].line = line; delete wanted[i].column; moved = true; }
            });
            if (moved) response = await ask();
            for (const b of response.body?.breakpoints || []) this.clean(b);
        }
        this.answer(request, response.body, response.success ? undefined : response.message);
    }

    clean(breakpoint) {
        if (/^Resolved locations: [1-9]/.test(breakpoint.message || '') || breakpoint.verified) delete breakpoint.message;
        else if (breakpoint.message) breakpoint.message = 'No code runs on this line.';
    }

    async on_setFunctionBreakpoints(request, args) {
        if (this.config.noDebug) { this.answer(request, { breakpoints: [] }); return; }
        this.functions = args.breakpoints || [];
        const response = await this.setFunctions();
        this.answer(request, response.success ? { breakpoints: (response.body?.breakpoints || []).slice(0, this.functions.length) } : undefined,
            response.success ? undefined : response.message);
    }

    // The editor's, then Dewy's: a panic, and where a `$breakpoint` would open its own prompt.
    functionBreakpoints() {
        return [
            ...this.functions, { name: '__breakpoint_prompt' },
            ...(this.panics && this.config.stopOnPanic !== false ? [{ name: '__panic' }] : []),
        ];
    }

    async setFunctions() {
        const response = await this.ask('setFunctionBreakpoints', { breakpoints: this.functionBreakpoints() });
        const list = (response.body?.breakpoints || []).map((b) => b.id);
        const mine = this.functions.length;
        this.promptBreakpoint = list[mine];
        this.panicBreakpoint = list[mine + 1];
        return response;
    }

    async on_setExceptionBreakpoints(request, args) {
        if (this.config.noDebug) { this.answer(request); return; }
        this.panics = (args.filters || []).includes('panic') || (args.filterOptions || []).some((f) => f.filterId === 'panic');
        await this.setFunctions();
        this.pass(request, { ...args, filters: [], filterOptions: [] }, (answer) => { delete answer.body; });
    }

    // The frames a Dewy programmer knows: their own and the library's (dimmed), not the startup
    // code nor the ones a panic stops in.
    async frames(threadId) {
        const response = await this.ask('stackTrace', { threadId, startFrame: 0, levels: 1000 });
        if (!response.success) throw new Error(response.message || 'no stack');
        let frames = (response.body.stackFrames || []).filter((f) => f.name !== '_start' && f.name !== '__main_entry' && !(f.line === 0 && /\.jo$/.test(f.source?.path || '')));
        const library = (f) => f.source?.path && (f.source.path.endsWith('.jo') || (this.config.lib && path.resolve(f.source.path).startsWith(path.resolve(this.config.lib) + path.sep)));
        const own = frames.findIndex((f) => f.source?.path && !library(f));
        this.hidden.delete(threadId);
        if (own > 0 && frames.slice(0, own).some((f) => /^(__panic|__dewy_breakpoint$)/.test(f.name))) {
            frames = frames.slice(own);
            this.hidden.set(threadId, frames[0]);
        }
        for (const f of frames) {
            const initializer = /^init_(.+)$/.exec(f.name);
            if (initializer && f.source?.path && path.basename(f.source.path, '.dewy') === initializer[1]) f.name = path.basename(f.source.path);
            if (library(f)) {
                f.presentationHint = 'subtle';
                f.source.presentationHint = 'deemphasize';
            }
            this.frameNames ??= new Map();
            this.frameNames.set(f.id, f);
        }
        return frames;
    }

    // A step from code the stack leaves out (what a `$breakpoint` calls): first out of it, to the
    // line the editor shows, then as asked.
    async stepFrom(request, args) {
        const { threadId } = args;
        const shown = this.hidden.get(threadId);
        if (!shown) { this.write(request); return; }
        this.hidden.delete(threadId);
        this.stepping = { threadId, command: request.command, name: shown.name, line: shown.line };
        this.answer(request);
        await this.ask('stepOut', { threadId });
    }

    on_next(request, args) { return this.stepFrom(request, args); }

    on_stepIn(request, args) { return this.stepFrom(request, args); }

    on_stepOut(request, args) { return this.stepFrom(request, args); }

    // Whether a stop is one a step goes on from (stepFrom).
    async goesOn(body) {
        const { stepping } = this;
        if (!stepping || body.threadId !== stepping.threadId || body.reason !== 'step') { this.stepping = null; return false; }
        const { threadId } = stepping;
        const response = await this.ask('stackTrace', { threadId, startFrame: 0, levels: 1 });
        const frame = response.body?.stackFrames?.[0];
        if (!frame || /^__/.test(frame.name)) { this.ask('stepOut', { threadId }); return true; }
        this.stepping = null;
        if (frame.name !== stepping.name || frame.line !== stepping.line) return false;
        this.ask(stepping.command === 'stepIn' ? 'next' : stepping.command, { threadId });
        return true;
    }

    async on_stackTrace(request, args) {
        const frames = await this.frames(args.threadId);
        const start = args.startFrame || 0;
        this.answer(request, { stackFrames: frames.slice(start, args.levels ? start + args.levels : undefined), totalFrames: frames.length });
    }

    async variables(reference, args = {}) {
        const response = await this.ask('variables', { ...args, variablesReference: reference });
        if (!response.success) throw new Error(response.message || 'no variables');
        return (response.body.variables || []).filter((v) => !hiddenName(v.name)).map((v) => this.shown(v));
    }

    shown(value) {
        value.type = typeName(value.type);
        const text = value.value ?? value.result ?? '';
        if (value.variablesReference && isLeaf(value.type, text)) value.variablesReference = 0;
        return value;
    }

    async on_scopes(request, args) {
        const response = await this.ask('scopes', args);
        if (!response.success) throw new Error(response.message || 'no scopes');
        const scopes = response.body.scopes || [];
        const local = scopes.find((s) => s.name === 'Local');
        const globals = scopes.find((s) => s.name === 'Static');
        const out = [];
        const top = /\.dewy$/.test(this.frameNames?.get(args.frameId)?.name || '');
        if (local) out.push({ ...local, name: 'Locals', expensive: false, presentationHint: 'locals' });
        if (globals && (await this.variables(globals.variablesReference)).length) {
            // (a file's top-level code: its variables are the file's)
            if (top && local) this.scopes.set(local.variablesReference, globals.variablesReference);
            else out.push({ ...globals, name: 'Globals', expensive: false });
        }
        if (top && out.length) out[0].name = 'Variables';
        this.answer(request, { scopes: out });
    }

    async on_variables(request, args) {
        const list = await this.variables(args.variablesReference, args);
        const more = this.scopes.get(args.variablesReference);
        if (more !== undefined) list.push(...await this.variables(more));
        this.answer(request, { variables: list });
    }

    async evaluate(expression, frameId, context) {
        const response = await this.ask('evaluate', { expression: `/py dewy_lldb.evaluate(${JSON.stringify(expression)})`, frameId, context });
        if (!response.success) throw new Error((response.message || '').replace(/^evaluate failed: /, ''));
        const body = response.body;
        // (a text the printers computed: the type is only how it came)
        if (/^char\[\d+\]$/.test(body.type || '')) {
            delete body.type;
            body.variablesReference = 0;
        } else this.shown(body);
        return body;
    }

    async on_evaluate(request, args) {
        // (the console: "`command" is lldb's own)
        if (args.context === 'repl' && /^[`/]/.test(args.expression)) {
            this.pass(request, { ...args, expression: args.expression.replace(/^`/, '/cmd ') });
            return;
        }
        const context = args.context === 'repl' ? 'watch' : args.context;
        this.answer(request, await this.evaluate(args.expression.trim(), args.frameId, context));
    }

    async on_setVariable(request, args) {
        const references = [args.variablesReference, this.scopes.get(args.variablesReference)].filter((r) => r !== undefined);
        for (const reference of references) {
            const old = (await this.variables(reference)).find((v) => v.name === args.name);
            if (!old) continue;
            const text = args.value.trim();
            let value = text;
            if (/^int(<.*>)?$/.test(old.type) && /^-?\d+$/.test(text) && Math.abs(Number(text)) < 2 ** 61) value = String(BigInt(text) * 2n); // (an int's word)
            else if (!(/^(u?int\d+|float\d+)$/.test(old.type) && /^-?[\d.e+-]+$/.test(text)) && !(old.type === 'bool' && /^(true|false)$/.test(text))) {
                throw new Error('only a number or a truth can be changed here');
            }
            let response = await this.ask('setVariable', { ...args, variablesReference: reference, value });
            // (lldb reads a number for some places as if none could be negative)
            if (!response.success && /^-\d+$/.test(value)) response = await this.ask('setVariable', { ...args, variablesReference: reference, value: String(BigInt.asUintN(64, BigInt(value))) });
            if (!response.success) throw new Error(response.message);
            const now = (await this.variables(reference)).find((v) => v.name === args.name);
            this.answer(request, { value: now ? now.value : text, type: now?.type, variablesReference: 0 });
            return;
        }
        throw new Error(`no variable ${args.name}`);
    }

    on_exceptionInfo(request) {
        const stop = this.stopped || {};
        this.answer(request, {
            exceptionId: stop.name || 'stopped', description: stop.text || '', breakMode: 'always',
        });
    }

    async on_threads(request) {
        const response = await this.ask('threads');
        if (!response.success) throw new Error(response.message);
        this.answer(request, {
            threads: (response.body.threads || []).map((t) => {
                const number = /^(\d+): tid=/.exec(t.name);
                return { id: t.id, name: number ? (number[1] === '1' ? 'main' : `thread ${number[1]}`) : t.name };
            }),
        });
    }

    // ---- from the debugger
    fromDebugger(message) {
        if (message.type === 'response') {
            const take = this.waiting.get(message.request_seq);
            if (take) {
                this.waiting.delete(message.request_seq);
                take(message);
                return;
            }
            const change = this.pending.get(message.request_seq);
            if (change) {
                this.pending.delete(message.request_seq);
                if (message.success) change(message);
            }
            if (message.command === 'launch') this.config.launched = true;
        } else if (message.type === 'event') {
            if (message.event === 'output' && !this.keep(message.body)) return;
            if (message.event === 'module') return;
            if (message.event === 'breakpoint') {
                this.clean(message.body.breakpoint);
                if ([this.panicBreakpoint, this.promptBreakpoint].includes(message.body.breakpoint.id)) return;
            }
            if (message.event === 'continued') {
                if (this.leaving) return;
                this.stopped = null;
            }
            if (message.event === 'stopped') {
                if (this.atPrompt(message.body)) { this.leavePrompt(message); return; }
                this.goesOn(message.body).catch(() => false).then(async (on) => {
                    if (on) return;
                    try { await this.stop(message); } catch { /* as the debugger has it */ }
                    this.sendMessage(message);
                });
                return;
            }
            if (message.event === 'terminated') this.over = true;
        } else if (message.type === 'request' && message.command === 'runInTerminal') {
            message.arguments.title = this.source ? path.basename(this.source) : 'Dewy';
        }
        this.sendMessage(message);
    }

    // The console keeps what the program wrote and what went wrong.
    keep(body) {
        const text = body.output || '';
        if (/^Stop reason: signal SIGTRAP/.test(text)) return false;
        if (body.category !== 'console' && body.category) return true;
        if (/^(Launching|Launched process|Launching:|Console is in|Executing script|Breakpoint |Process \d+ launched)/.test(text)) return false;
        const exit = /^Process exited with code (-?\d+)/.exec(text);
        if (exit) body.output = `The program exited with status ${exit[1]}.\n`;
        return text.trim() !== '';
    }

    // A `$breakpoint`, where the program cannot tell that a debugger is there (on Linux it can, and
    // stops by itself: lib/core/os.jo, __debugger_stop): it is about to open its own prompt, in the
    // terminal. The editor is the prompt here: skip it, and stop in the function it is in.
    atPrompt(body) {
        return this.promptBreakpoint !== undefined && (body.hitBreakpointIds || []).includes(this.promptBreakpoint);
    }

    async leavePrompt(message) {
        const { threadId } = message.body;
        const frame = async () => (await this.ask('stackTrace', { threadId, startFrame: 0, levels: 1 })).body?.stackFrames?.[0];
        this.leaving = true;
        await this.ask('evaluate', { expression: '/cmd thread return', context: 'repl', frameId: (await frame())?.id });
        await this.ask('stepOut', { threadId });
    }

    // Why the program stopped, in an editor's words: a panic is an error, shown at its line.
    async stop(message) {
        const body = message.body;
        this.scopes.clear();
        this.stopped = null;
        if (this.leaving) {
            this.leaving = false;
            body.reason = 'breakpoint';
            body.description = 'Paused on $breakpoint';
            return;
        }
        if (body.reason === 'exception') {
            const top = await this.ask('stackTrace', { threadId: body.threadId, startFrame: 0, levels: 1 });
            if (top.body?.stackFrames?.[0]?.name === '__debugger_stop') {
                body.reason = 'breakpoint';
                body.description = 'Paused on $breakpoint';
                return;
            }
            this.stopped = { name: 'The program crashed', text: body.description || body.text || '' };
            return;
        }
        if (!(body.hitBreakpointIds || []).includes(this.panicBreakpoint) || this.panicBreakpoint === undefined) return;
        body.reason = 'exception';
        body.description = 'Paused on a panic';
        body.text = 'panic';
        delete body.hitBreakpointIds;
        const response = await this.ask('stackTrace', { threadId: body.threadId, startFrame: 0, levels: 1 });
        const frame = response.body?.stackFrames?.[0];
        let text = '';
        if (frame) {
            const scopes = await this.ask('scopes', { frameId: frame.id });
            const local = (scopes.body?.scopes || []).find((s) => s.name === 'Local');
            const list = local ? await this.ask('variables', { variablesReference: local.variablesReference }) : {};
            const said = (list.body?.variables || []).find((v) => v.type === 'string');
            if (said) { try { text = JSON.parse(said.value); } catch { text = said.value; } }
        }
        this.stopped = { name: 'panic', text };
    }

    dispose() {
        if (this.child.exitCode === null) this.child.kill();
    }
}

module.exports = { DewyAdapter, adapterIn };

if (require.main === module) {
    const adapter = adapterIn(process.argv[2] || '');
    if (!adapter) {
        process.stderr.write('usage: node core-adapter.js CODELLDB_DIRECTORY\n');
        process.exit(1);
    }
    const write = (message) => {
        const body = Buffer.from(JSON.stringify(message));
        process.stdout.write(`Content-Length: ${body.length}\r\n\r\n`);
        process.stdout.write(body);
        if (message.type === 'event' && message.event === 'terminated') setTimeout(() => process.exit(0), 500).unref();
    };
    const dewy = new DewyAdapter({ adapter, send: write });
    // (the same framing, from the editor)
    let input = Buffer.alloc(0);
    process.stdin.on('data', (data) => {
        input = Buffer.concat([input, data]);
        for (;;) {
            const end = input.indexOf('\r\n\r\n');
            if (end < 0) return;
            const length = parseInt(/Content-Length: (\d+)/.exec(input.toString('latin1', 0, end))[1], 10);
            if (input.length < end + 4 + length) return;
            const message = JSON.parse(input.toString('utf8', end + 4, end + 4 + length));
            input = input.subarray(end + 4 + length);
            dewy.handleMessage(message);
        }
    });
    process.stdin.on('end', () => { dewy.dispose(); process.exit(0); });
}
