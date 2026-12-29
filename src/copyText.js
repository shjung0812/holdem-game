export async function copyText(text, input) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Try the selection-based copy for browsers that deny clipboard access.
    }
  }

  const temporary = !input;
  const field = input || document.createElement('textarea');
  if (temporary) {
    field.value = text;
    field.readOnly = true;
    Object.assign(field.style, { position: 'fixed', top: '0', left: '0', opacity: '0' });
    document.body.appendChild(field);
  }
  try {
    field.focus();
    field.select();
    field.setSelectionRange(0, field.value.length);
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    if (temporary) field.remove();
  }
}
