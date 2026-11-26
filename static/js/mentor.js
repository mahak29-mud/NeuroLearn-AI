const form = document.getElementById('chat-form');
const input = document.getElementById('chat-input');
const messages = document.getElementById('chat-messages');

// Escape HTML to prevent unsafe content from being rendered.
function escapeHTML(text) {
    return text.replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    })[char]);
}

// Format inline Markdown.
function formatInline(text) {
    return text
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/__(.*?)__/g, '<strong>$1</strong>')
        .replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, '<em>$1</em>');
}

// Convert Markdown into safe HTML.
function renderMarkdown(text) {
    const lines = text.split('\n');
    let html = '';
    let inCode = false;
    let codeLines = [];
    let listType = null;

    function closeList() {
        if (listType) {
            html += `</${listType}>`;
            listType = null;
        }
    }

    for (const line of lines) {
        const trimmed = line.trim();

        // Code blocks
        if (trimmed.startsWith('```')) {
            closeList();

            if (!inCode) {
                inCode = true;
                codeLines = [];
            } else {
                html += `<pre><code>${codeLines.join('\n')}</code></pre>`;
                inCode = false;
            }
            continue;
        }

        if (inCode) {
            codeLines.push(escapeHTML(line));
            continue;
        }

        if (!trimmed) {
            closeList();
            continue;
        }

        // Headings
        const heading = trimmed.match(/^(#{1,6})\s+(.+)$/);

        if (heading) {
            closeList();
            const level = heading[1].length;
            html += `<h${level}>${formatInline(escapeHTML(heading[2]))}</h${level}>`;
            continue;
        }

        // Horizontal rules
        if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
            closeList();
            continue;
        }

        // Blockquotes
        if (trimmed.startsWith('>')) {
            closeList();
            const quote = trimmed.replace(/^>\s?/, '');
            html += `<blockquote>${formatInline(escapeHTML(quote))}</blockquote>`;
            continue;
        }

        // Bullet lists
        const bullet = trimmed.match(/^[-*+]\s+(.+)$/);

        if (bullet) {
            if (listType !== 'ul') {
                closeList();
                html += '<ul>';
                listType = 'ul';
            }

            html += `<li>${formatInline(escapeHTML(bullet[1]))}</li>`;
            continue;
        }

        // Numbered lists
        const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);

        if (numbered) {
            if (listType !== 'ol') {
                closeList();
                html += '<ol>';
                listType = 'ol';
            }

            html += `<li>${formatInline(escapeHTML(numbered[1]))}</li>`;
            continue;
        }

        closeList();

        // Normal paragraphs
        html += `<p>${formatInline(escapeHTML(trimmed))}</p>`;
    }

    closeList();

    if (inCode) {
        html += `<pre><code>${codeLines.join('\n')}</code></pre>`;
    }

    return html;
}

// Create chat messages.
function bubble(text, who) {
    const el = document.createElement('div');
    el.className = 'chat-bubble ' + who;

    if (who === 'assistant') {
        el.innerHTML = renderMarkdown(text);
    } else {
        el.textContent = text;
    }

    messages.appendChild(el);
    messages.scrollTop = messages.scrollHeight;

    return el;
}

// Send messages to Flask.
async function send(text) {
    if (!text.trim()) return;

    bubble(text, 'user');
    input.value = '';

    const pending = bubble(
        'NeuroLearn is thinking...',
        'assistant'
    );

    form.querySelector('button').disabled = true;

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: text
            })
        });

        const data = await response.json();

        pending.innerHTML = renderMarkdown(
            data.reply || 'No answer received.'
        );

    } catch (error) {
        pending.textContent =
            'Unable to reach the server. Please try again.';
    } finally {
        form.querySelector('button').disabled = false;
        input.focus();
        messages.scrollTop = messages.scrollHeight;
    }
}

// Form submission.
form.addEventListener('submit', event => {
    event.preventDefault();
    send(input.value);
});

// Suggested prompts.
document.querySelectorAll('[data-prompt]').forEach(button => {
    button.addEventListener('click', () => {
        send(button.dataset.prompt);
    });
});