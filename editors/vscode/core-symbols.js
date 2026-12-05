// Dewy: Insert Symbol…: a searchable list of the symbols a Dewy name can hold (Greek letters,
// subscripts and the like), from the language server's table (`dewy/symbols`, the same one that
// completes `\Delta` in code and turns `\Delta` into `Δ` in a rename's new name). Enter inserts
// the symbol at every cursor of the editor; the copy button (or no editor) puts it on the
// clipboard, for anywhere else: a search box, a terminal, another program. Symbols used lately
// come first.

const RECENT_KEY = 'dewy.recentSymbols';
const RECENT_COUNT = 6;

function activate(context, vscode, ask) {
    let table = null;

    async function symbols() {
        if (!table) {
            const result = await ask('dewy/symbols', {});
            if (Array.isArray(result) && result.length > 0) table = result;
        }
        return table;
    }

    function remember(symbol) {
        const recent = context.globalState.get(RECENT_KEY, []).filter((s) => s !== symbol);
        recent.unshift(symbol);
        context.globalState.update(RECENT_KEY, recent.slice(0, RECENT_COUNT));
    }

    async function copy(entry) {
        await vscode.env.clipboard.writeText(entry.symbol);
        remember(entry.symbol);
        vscode.window.setStatusBarMessage(`Copied ${entry.symbol} (\\${entry.name})`, 3000);
    }

    async function insert(entry, editor) {
        const done = await editor.edit((edit) => {
            for (const selection of editor.selections) edit.replace(selection, entry.symbol);
        });
        if (done) remember(entry.symbol);
    }

    async function pick() {
        const list = await symbols();
        if (!list) {
            vscode.window.showWarningMessage('Dewy: the language server is not running (open a .dewy file, or check dewy.core.path).');
            return;
        }
        const editor = vscode.window.activeTextEditor;
        const copyButton = { iconPath: new vscode.ThemeIcon('copy'), tooltip: 'Copy to the clipboard' };
        const item = (entry) => ({
            label: entry.symbol,
            description: `\\${entry.name}`,
            detail: entry.description,
            buttons: [copyButton],
            entry,
        });
        const recent = context.globalState.get(RECENT_KEY, [])
            .map((symbol) => list.find((entry) => entry.symbol === symbol)).filter(Boolean);
        const items = [];
        if (recent.length > 0) {
            items.push({ label: 'recently used', kind: vscode.QuickPickItemKind.Separator });
            items.push(...recent.map(item));
            items.push({ label: 'all', kind: vscode.QuickPickItemKind.Separator });
        }
        items.push(...list.map(item));
        const quick = vscode.window.createQuickPick();
        quick.items = items;
        quick.matchOnDescription = true;
        quick.matchOnDetail = true;
        quick.placeholder = editor
            ? 'Insert a symbol (search by name: delta, \\Delta, subscript 1); the copy button copies it'
            : 'Copy a symbol to the clipboard (search by name: delta, \\Delta, subscript 1)';
        quick.onDidTriggerItemButton(async ({ item: chosen }) => {
            quick.hide();
            await copy(chosen.entry);
        });
        quick.onDidAccept(async () => {
            const chosen = quick.selectedItems[0];
            quick.hide();
            if (!chosen?.entry) return;
            if (editor && !editor.document.isClosed) await insert(chosen.entry, editor);
            else await copy(chosen.entry);
        });
        quick.onDidHide(() => quick.dispose());
        quick.show();
    }

    context.subscriptions.push(vscode.commands.registerCommand('dewy.insertSymbol', pick));
}

module.exports = { activate };
