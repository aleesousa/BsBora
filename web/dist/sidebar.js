// Restaurar antes do CSS evita deslocar o conteúdo ao carregar a página.
(() => {
  const storageKey = 'bsbora.sidebar';
  const root = document.documentElement;
  let collapsed = false;

  try {
    collapsed = localStorage.getItem(storageKey) === 'collapsed';
  } catch {
    // O menu continua funcionando quando o armazenamento está bloqueado.
  }

  function applySidebar() {
    root.dataset.sidebar = collapsed ? 'collapsed' : 'expanded';
    const button = document.getElementById('sidebar-toggle');
    if (!button) return;
    const label = collapsed ? 'Expandir barra lateral' : 'Recolher barra lateral';
    button.setAttribute('aria-expanded', String(!collapsed));
    button.setAttribute('aria-label', label);
    button.title = label;
    button.querySelector('span').textContent = collapsed ? 'Expandir menu' : 'Recolher menu';
  }

  applySidebar();
  document.addEventListener('DOMContentLoaded', () => {
    applySidebar();
    document.getElementById('sidebar-toggle').addEventListener('click', () => {
      collapsed = !collapsed;
      applySidebar();
      try {
        localStorage.setItem(storageKey, collapsed ? 'collapsed' : 'expanded');
      } catch {
        // A escolha permanece ativa nesta página mesmo sem persistência.
      }
    });
  });
})();
