const root = document.documentElement;
const flip = document.getElementById('flip');
const form = document.querySelector('form[data-add]');
const variants = JSON.parse(document.getElementById('variants')?.textContent || '[]');
const press = (group, button) => group.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b === button)));

document.getElementById('turn')?.addEventListener('click', (e) => {
  const back = flip.classList.toggle('back');
  e.currentTarget.textContent = back ? 'See front' : 'See back';
});

// Pick the variant that matches the selected colour and size.
function sync() {
  const colour = document.querySelector('[data-colour][aria-pressed=true]');
  const size = document.querySelector('[data-size][aria-pressed=true]');
  const match = variants.find((v) => v.option1 === colour?.dataset.colour && v.option2 === size?.dataset.size);
  const button = form?.querySelector('.add');
  if (!button) return;
  if (match) form.elements.id.value = match.id;
  button.disabled = !match || !match.available;
  button.classList.remove('done');
  button.textContent = button.disabled ? 'Sold out' : 'Add to bag';
}
document.querySelectorAll('[data-colour]').forEach((b) => b.addEventListener('click', () => {
  press(b.parentElement, b);
  root.style.setProperty('--garment', b.dataset.hex);
  root.style.setProperty('--print', b.dataset.print);
  document.getElementById('colour-name').textContent = b.dataset.colour;
  sync();
}));
document.querySelectorAll('[data-size]').forEach((b) => b.addEventListener('click', () => { press(b.parentElement, b); sync(); }));

form?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('.add');
  try {
    const response = await fetch(`${window.Shopify?.routes?.root || '/'}cart/add.js`, { method: 'POST', body: new FormData(form) });
    if (!response.ok) throw new Error((await response.json()).description);
    document.getElementById('bag-count').textContent = Number(document.getElementById('bag-count').textContent) + 1;
    button.classList.add('done');
    button.textContent = 'Added to bag ✓';
  } catch (error) {
    button.textContent = error.message || 'Could not add it. Try again.';
  }
});

const guide = document.getElementById('guide');
document.getElementById('open-guide')?.addEventListener('click', () => guide.showModal());

// Sticky buy bar once the main button scrolls away.
const bar = document.getElementById('sticky');
if (bar && form) {
  new IntersectionObserver(([e]) => bar.classList.toggle('show', !e.isIntersecting && e.boundingClientRect.top < 0)).observe(form);
  bar.querySelector('button').addEventListener('click', () => form.requestSubmit());
}
