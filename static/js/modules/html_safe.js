// ==========================================================================
// SAÍDA SEGURA EM HTML: escape de texto, argumentos de handler e Markdown
// Carregado antes dos demais módulos, que usam estas funções como globais.
// ==========================================================================

const _HTML_ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

/** Texto dentro de HTML ou de atributo entre aspas. */
function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => _HTML_ENTITIES[ch]);
}

/** Texto como argumento em handler inline: onclick="fn(${jsArg(nome)})", sem aspas em volta. */
function jsArg(value) {
    return escapeHtml(JSON.stringify(String(value ?? "")));
}

/** Markdown de IA, guias ou histórico em HTML sanitizado. Sem as bibliotecas, mostra o texto puro. */
function renderMarkdown(text) {
    const raw = String(text ?? "");
    if (typeof marked === "undefined" || typeof DOMPurify === "undefined") {
        return escapeHtml(raw).replace(/\n/g, "<br>");
    }
    return DOMPurify.sanitize(marked.parse(raw), { FORBID_TAGS: ["style", "form", "input", "textarea", "select", "button"] });
}

window.escapeHtml = escapeHtml;
window.jsArg = jsArg;
window.renderMarkdown = renderMarkdown;
