const toggle = document.querySelector('#show');
toggle?.addEventListener('click', () => {
  const input = toggle.previousElementSibling;
  input.type = input.type === 'password' ? 'text' : 'password';
  toggle.textContent = input.type === 'text' ? 'Hide' : 'Show';
});
const search = document.querySelector('#search');
function filterRows() {
  const query = search.value.trim().toLowerCase();
  const eligible = document.querySelector('#eligible')?.checked;
  let count = 0;
  document.querySelectorAll('[data-row]').forEach(row => {
    row.hidden = !row.textContent.toLowerCase().includes(query) || (eligible && !row.dataset.eligible);
    if (!row.hidden) count++;
  });
  document.querySelector('#empty').hidden = count > 0;
}
search?.addEventListener('input', filterRows);
document.querySelector('#eligible')?.addEventListener('change', filterRows);
document.querySelectorAll('[data-confirm]').forEach(form => form.addEventListener('submit', e => {
  if (!confirm(form.dataset.confirm)) e.preventDefault();
}));
