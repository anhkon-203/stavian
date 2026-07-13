/**
 * markdown.js — Simple markdown parser utility.
 * Converts basic Markdown structures (headers, lists, bold, italic, code, blockquotes, HR, links) to safe HTML.
 */
export function renderMarkdownToHtml(text) {
  if (!text) return '';

  const escape = (s) =>
    s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
     .replace(/"/g, '&quot;').replace(/'/g, '&#039;');

  const inline = (s) => {
    s = s.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/__(.*?)__/g, '<strong>$1</strong>');
    s = s.replace(/\*(.*?)\*/g, '<em>$1</em>');
    s = s.replace(/_(.*?)_/g, '<em>$1</em>');
    s = s.replace(/`(.*?)`/g, '<code class="bg-indigo-50 px-1 py-0.5 rounded text-indigo-600 font-mono text-[11px]">$1</code>');
    // URLs
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener" class="text-indigo-600 underline hover:text-indigo-800">$1</a>');
    return s;
  };

  const lines = text.split('\n');
  const html = [];
  let inList = false;
  let listType = 'ul'; // 'ul' | 'ol'

  const closeList = () => {
    if (inList) {
      html.push(`</${listType}>`);
      inList = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      closeList();
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      closeList();
      html.push('<hr class="border-t border-gray-200 my-3" />');
      continue;
    }

    // Headers
    if (trimmed.startsWith('### ')) {
      closeList();
      html.push(`<h5 class="text-xs font-bold text-gray-900 mt-4 mb-1.5 flex items-center gap-1.5">
        <span class="w-1 h-3.5 bg-indigo-400 rounded-full inline-block shrink-0"></span>
        ${inline(escape(trimmed.slice(4)))}
      </h5>`);
      continue;
    }
    if (trimmed.startsWith('## ')) {
      closeList();
      html.push(`<h4 class="text-sm font-bold text-gray-900 mt-5 mb-2 border-b border-gray-100 pb-1">${inline(escape(trimmed.slice(3)))}</h4>`);
      continue;
    }
    if (trimmed.startsWith('# ')) {
      closeList();
      html.push(`<h3 class="text-base font-bold text-indigo-700 mt-5 mb-2">${inline(escape(trimmed.slice(2)))}</h3>`);
      continue;
    }

    // Blockquote
    if (trimmed.startsWith('> ')) {
      closeList();
      html.push(`<blockquote class="border-l-2 border-indigo-300 pl-3 italic text-gray-500 text-xs my-1.5">${inline(escape(trimmed.slice(2)))}</blockquote>`);
      continue;
    }

    // Unordered list
    const ulMatch = trimmed.match(/^[-*•]\s+(.*)/);
    if (ulMatch) {
      if (!inList || listType !== 'ul') {
        closeList();
        html.push('<ul class="space-y-1 my-1.5 ml-1">');
        inList = true;
        listType = 'ul';
      }
      html.push(`<li class="flex gap-2 text-xs text-gray-700 leading-relaxed">
        <span class="mt-1.5 w-1.5 h-1.5 bg-indigo-400 rounded-full shrink-0"></span>
        <span>${inline(escape(ulMatch[1]))}</span>
      </li>`);
      continue;
    }

    // Ordered list
    const olMatch = trimmed.match(/^(\d+)\.\s+(.*)/);
    if (olMatch) {
      if (!inList || listType !== 'ol') {
        closeList();
        html.push('<ol class="space-y-1 my-1.5 ml-1 list-decimal list-inside">');
        inList = true;
        listType = 'ol';
      }
      html.push(`<li class="text-xs text-gray-700 leading-relaxed">${inline(escape(olMatch[2]))}</li>`);
      continue;
    }

    // Regular paragraph
    closeList();
    html.push(`<p class="text-xs text-gray-700 leading-relaxed my-1">${inline(escape(trimmed))}</p>`);
  }

  closeList();
  return html.join('\n');
}
