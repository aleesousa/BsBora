(() => {
  const root = document.documentElement;
  const browserColors = { dark: '#0c1623', light: '#f5f9fc' };
  let theme = 'dark';

  function applyTheme(next) {
    if (!Object.hasOwn(browserColors, next)) return;
    theme = next;
    root.dataset.theme = next;
    document.querySelector('meta[name="theme-color"]').content = browserColors[next];

    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      const label = next === 'dark' ? 'Ativar tema claro' : 'Ativar tema escuro';
      button.setAttribute('aria-label', label);
      button.title = label;
    });
  }

  applyTheme(theme);
  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(theme);
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.addEventListener('click', () => {
        applyTheme(theme === 'dark' ? 'light' : 'dark');
        document.dispatchEvent(new CustomEvent('bsbora:preference-change', { detail: { key: 'theme', value: theme } }));
      });
    });
  });
  document.addEventListener('bsbora:preferences', event => applyTheme(event.detail.theme));
})();
