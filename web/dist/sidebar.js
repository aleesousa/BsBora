(() => {
  const root = document.documentElement;
  let collapsed = false;

  function applySidebar() {
    root.dataset.sidebar = collapsed ? 'collapsed' : 'expanded';
    const button = document.getElementById('sidebar-toggle');
    if (!button) return;
    const label = collapsed ? 'Expandir barra lateral' : 'Recolher barra lateral';
    button.setAttribute('aria-expanded', String(!collapsed));
    button.setAttribute('aria-label', label);
    button.title = label;
  }

  applySidebar();
  document.addEventListener('DOMContentLoaded', () => {
    applySidebar();
    document.getElementById('sidebar-toggle').addEventListener('click', () => {
      collapsed = !collapsed;
      applySidebar();
      document.dispatchEvent(new CustomEvent('bsbora:preference-change', { detail: { key: 'sidebar', value: root.dataset.sidebar } }));
    });
  });
  document.addEventListener('bsbora:preferences', event => {
    collapsed = event.detail.sidebar === 'collapsed';
    applySidebar();
  });
})();
