const markdownLink = String.raw`!?\[([^\]\n]+)\]\((<[^\s>]+>|(?:[^\s()]|\([^\s()]*\))+)\)`;
const bareLink = String.raw`<?\bhttps?:\/\/(?:[^\s<>"'()\[\]\x60\\]|\([^\s<>"'()]*\))+>?`;
const emphasis = String.raw`\*\*([^*]+)\*\*|__([^_]+)__|\*([^*]+)\*`;
const inlineToken = new RegExp([markdownLink, bareLink, '`[^`]+`', emphasis].join('|'), 'gi');

function link(document, href, label) {
  if (!/^https?:\/\//i.test(href)) return null;
  let url;
  try { url = new URL(href); } catch { return null; }
  const anchor = document.createElement('a');
  anchor.href = url.href;
  anchor.target = '_blank';
  anchor.rel = 'noopener noreferrer';
  anchor.textContent = label;
  return anchor;
}

function appendInline(element, text, source = false) {
  const document = element.ownerDocument;
  let offset = 0;
  for (const match of text.matchAll(inlineToken)) {
    const [token, label, destination, bold, boldUnderscore, italic] = match;
    element.append(text.slice(offset, match.index));
    offset = match.index + token.length;

    if (label) {
      const anchor = !token.startsWith('!') && link(document, destination.replace(/^<|>$/g, ''), label);
      element.append(anchor || token);
    } else if (/^<?https?:/i.test(token)) {
      const href = token.startsWith('<') ? token.replace(/^<|>$/g, '') : token.replace(/[.,;:!?]+$/, '');
      const anchor = link(document, href, source ? 'Consultar fonte' : href);
      element.append(anchor || token);
      if (anchor && !token.startsWith('<')) element.append(token.slice(href.length));
    } else {
      const code = token.startsWith('`');
      const node = document.createElement(code ? 'code' : italic ? 'em' : 'strong');
      node.textContent = code ? token.slice(1, -1) : bold ?? boldUnderscore ?? italic;
      element.append(node);
    }
  }
  element.append(text.slice(offset));
}

export function renderChatResponse(container, text) {
  const document = container.ownerDocument;
  const content = document.createElement('div');
  content.className = 'chat-response';
  container.append(content);

  function add(parent, tag, value, className) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    appendInline(node, value, className === 'chat-response-source');
    parent.append(node);
    return node;
  }

  // As conversas salvas podem conter escapes de Markdown em listas, quebras e URLs.
  const normalized = text.replace(/\r\n?/g, '\n')
    .replace(/\\(?=\n|$)/g, '')
    .replace(/^(\s*\d+)\\([.)])(?=\s)/gm, '$1$2')
    .replace(/https?\\?:\\?\/\\?\/[^\s<>"']+/gi, url => url.replace(/\\([:/.?&=_#-])/g, '$1'));

  for (const block of normalized.trim().split(/\n[ \t]*\n+/)) {
    const lines = block.split('\n').map(line => line.trim()).filter(Boolean);
    if (!lines.length) continue;
    const [first, title, ...details] = lines;
    const date = first.match(/^\d+\.\s+(\d{1,2} de .+ de \d{4} · (?:Manhã|Tarde|Noite))$/u);
    const itinerary = title && (date || /^(?:Seu roteiro sugerido|Passeio avaliado) para \d{2}\/\d{2}\/\d{4}$/.test(first));
    let parent = content;
    let body = lines;
    if (itinerary) {
      parent = document.createElement('section');
      parent.className = 'chat-response-trip';
      content.append(parent);
      add(parent, 'p', date?.[1] ?? first, 'chat-response-date');
      add(parent, 'h3', title);
      body = details;
    }

    let paragraph;
    let list;
    let facts;
    for (const line of body) {
      const heading = line.match(/^#{1,6}\s+(.+)$/);
      const source = line.match(/^(?:\*\*Fonte:?\*\*:?\s*|Fonte:\s*)(.+)$/i);
      const field = line.match(/^(Endereço|Funcionamento cadastrado|Duração estimada|Entradas para o grupo|Total previsto do grupo):\s+(.+)$/);
      const item = line.match(/^(?:([-+*])|(\d+)[.)])\s+(.+)$/);
      const time = line.match(/^(\d{1,2}:\d{2}) · (.+)$/);
      if (!field) facts = null;
      if (!item && !time) list = null;

      if (heading || /^(?:Seu roteiro sugerido|Seu roteiro na agenda|Outras opções avaliadas)$/.test(line)) {
        add(parent, 'h3', heading?.[1] ?? line);
      } else if (source) {
        add(parent, 'p', source[1].replace(/"$/, ''), 'chat-response-source');
      } else if (itinerary && field) {
        facts ??= parent.appendChild(document.createElement('dl'));
        const row = facts.appendChild(document.createElement('div'));
        add(row, 'dt', field[1]);
        add(row, 'dd', field[2]);
      } else if (item || time) {
        const tag = item?.[2] ? 'ol' : 'ul';
        if (list?.localName !== tag) {
          list = parent.appendChild(document.createElement(tag));
          if (item?.[2]) list.start = Number(item[2]);
          if (time) list.className = 'chat-response-schedule';
        }
        add(list, 'li', item?.[3] ?? `**${time[1]}** · ${time[2]}`);
      } else {
        const summary = line.match(/^(Total de entradas|Se chover):\s+(.+)$/);
        if (summary) add(parent, 'p', `**${summary[1]}:** ${summary[2]}`);
        else if (paragraph) {
          paragraph.append(document.createElement('br'));
          appendInline(paragraph, line);
          continue;
        } else {
          paragraph = add(parent, 'p', line);
          continue;
        }
      }
      paragraph = null;
    }
  }
}
