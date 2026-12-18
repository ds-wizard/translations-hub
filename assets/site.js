// Loaded in <head>: the saved theme has to apply before the page paints.
// localStorage can be unavailable (private modes, file previews): then the choice is just not kept.
const page = document.documentElement;
try { page.dataset.theme = localStorage.getItem('theme') || ''; } catch (e) {}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelector('.theme').addEventListener('click', () => {
    const dark = page.dataset.theme ? page.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    page.dataset.theme = dark ? 'light' : 'dark';
    try { localStorage.setItem('theme', page.dataset.theme); } catch (e) {}
  });

  for (const button of document.querySelectorAll('.more button')) {
    button.addEventListener('click', () => {
      const row = document.getElementById(button.getAttribute('aria-controls'));
      row.hidden = !row.hidden;
      button.setAttribute('aria-expanded', String(!row.hidden));
    });
  }

  // A link to a version or language opens the section it is in
  const target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  const section = target && target.closest('details');
  if (section) { section.open = true; target.scrollIntoView(); }

  const table = document.getElementById('glossary');
  if (!table) return;
  const language = document.getElementById('glossary-language');
  const search = document.getElementById('glossary-search');
  const show = () => {
    for (const cell of table.querySelectorAll('[data-lang]')) {
      cell.hidden = Boolean(language.value) && cell.dataset.lang !== language.value;
    }
    const wanted = search.value.trim().toLowerCase();
    let found = 0;
    for (const row of table.tBodies[0].rows) {
      const text = [...row.cells].filter(cell => !cell.hidden).map(cell => cell.textContent).join(' ');
      row.hidden = !text.toLowerCase().includes(wanted);
      found += !row.hidden;
    }
    document.getElementById('glossary-empty').hidden = found > 0;
  };
  // #de in the address selects German, so a language can be linked
  language.value = location.hash.slice(1);
  if (language.selectedIndex < 0) language.value = '';
  language.addEventListener('change', () => {
    history.replaceState(null, '', language.value ? '#' + language.value : location.pathname);
    show();
  });
  search.addEventListener('input', show);
  document.querySelector('.filters').hidden = false;
  show();
});
