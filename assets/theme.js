const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const shop = window.Shopify?.routes?.root || '/';
const money = (cents) => new Intl.NumberFormat('en-US', { style: 'currency', currency: window.Shopify?.currency?.active || 'USD' }).format(cents / 100);
const asset = (file) => document.body.dataset.asset.replace('calle-tote.webp', file);
const press = (buttons, on) => buttons.forEach((b) => b.setAttribute('aria-pressed', String(b === on)));

// File name of the render that shows a product in a colour.
function render(kind, colour, side = 'front') {
  const c = String(colour).toLowerCase();
  if (kind === 'hoodie') return `calle-hoodie-${c}-${side}.webp`;
  return kind === 'tee' ? `calle-tee-${c}.webp` : 'calle-tote.webp';
}

let timer;
function say(text) {
  const toast = $('#toast');
  toast.textContent = text;
  toast.classList.add('show');
  clearTimeout(timer);
  timer = setTimeout(() => toast.classList.remove('show'), 2600);
}

/* ---------- colour and side ---------- */
function paint(box, colour) {
  box.dataset.colour = colour;
  $$('[data-side]', box).forEach((img) => (img.src = asset(render(box.dataset.product, colour, img.dataset.side))));
  const name = $('[data-colour-name]', box);
  if (name) name.textContent = colour;
}
$$('[data-product]').forEach((box) =>
  $$('[data-colour].swatch', box).forEach((swatch) =>
    swatch.addEventListener('click', () => {
      press($$('.swatch', box), swatch);
      paint(box, swatch.dataset.colour);
      sync();
    })
  )
);
$('[data-turn]')?.addEventListener('click', (e) => {
  const back = $('.hero').classList.toggle('turned');
  e.currentTarget.setAttribute('aria-pressed', String(back));
  e.currentTarget.textContent = back ? 'See the front' : 'See the back';
});

/* ---------- bag drawer (Shopify Ajax cart API) ---------- */
const bag = $('.bag');
async function request(path, body) {
  const response = await fetch(shop + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(body) } : {});
  if (!response.ok) throw new Error((await response.json()).description);
  return response.json();
}

function draw(cart) {
  $('#bag-count').textContent = cart.item_count;
  $('#bag-total').textContent = money(cart.total_price);
  const goal = Number(document.body.dataset.freeShipping);
  $('#ship-text').textContent = cart.total_price >= goal ? 'Shipping is on us.' : `${money(goal - cart.total_price)} away from free shipping`;
  $('#ship-bar').style.width = `${Math.min(100, (cart.total_price / goal) * 100)}%`;
  const list = $('#bag-items');
  list.textContent = '';
  if (!cart.items.length) list.innerHTML = '<li class="none">Your bag is empty. The drop is one tap away.</li>';
  cart.items.forEach((item, index) => {
    const row = document.createElement('li');
    row.innerHTML = '<img alt=""><div><strong></strong><small></small><span></span></div><div class="stepper"><button type="button" aria-label="One less">−</button><output></output><button type="button" aria-label="One more">+</button></div>';
    $('img', row).src = item.image || asset(render(String(item.product_type).toLowerCase(), item.variant_options?.[0]));
    $('strong', row).textContent = item.product_title;
    $('small', row).textContent = (item.variant_options || []).join(' · ');
    $('span', row).textContent = money(item.final_line_price);
    $('output', row).textContent = item.quantity;
    $$('button', row).forEach((button, i) =>
      button.addEventListener('click', async () => draw(await request('cart/change.js', { line: index + 1, quantity: item.quantity + (i ? 1 : -1) })))
    );
    list.append(row);
  });
}

async function add(id) {
  try {
    await request('cart/add.js', { items: [{ id, quantity: 1 }] });
    draw(await request('cart.js'));
    if (!bag.open) bag.showModal();
  } catch (error) {
    say(error.message || 'Could not add it. Try again.');
  }
}

$('[data-open-bag]')?.addEventListener('click', async (event) => {
  event.preventDefault();
  draw(await request('cart.js'));
  bag.showModal();
});
$$('dialog').forEach((d) => d.addEventListener('click', (e) => { if (e.target === d || e.target.closest('[data-close]')) d.close(); }));
request('cart.js').then(draw).catch(() => {});

/* ---------- quick add on the drop grid ---------- */
$$('.card').forEach((card) => {
  const variants = JSON.parse($('script[type="application/json"]', card).textContent);
  $$('[data-quick]', card).forEach((button) =>
    button.addEventListener('click', () => {
      const oneSize = card.dataset.product === 'tote';
      const match = oneSize ? variants[0] : variants.find((v) => v.option1 === card.dataset.colour && v.option2 === button.dataset.quick);
      if (!match || !match.available) return say('That one is sold out.');
      add(match.id);
    })
  );
});

/* ---------- product page ---------- */
const pdp = $('.pdp');
const form = $('form[data-add], .pdp form');
function sync() {
  if (!pdp) return;
  const size = $('[data-size][aria-pressed="true"]', pdp)?.dataset.size;
  const variants = JSON.parse($('#variants').textContent);
  const match = variants.find((v) => v.option1 === pdp.dataset.colour && v.option2 === size);
  const button = $('.add', form);
  if (match) form.elements.id.value = match.id;
  button.disabled = !match || !match.available;
  button.textContent = button.disabled ? 'Sold out in this colour and size' : 'Add to bag';
  view($('[data-view][aria-pressed="true"]', pdp)?.dataset.view || 'front');
}
function view(name) {
  const main = $('.stage .main', pdp);
  const detail = { chest: 'calle-detail-chest.webp', print: 'calle-detail-back.webp' }[name];
  main.src = asset(detail || render('hoodie', pdp.dataset.colour, name));
  main.classList.toggle('photo', Boolean(detail));
}
if (pdp) {
  $$('[data-view]', pdp).forEach((b) => b.addEventListener('click', () => { press($$('[data-view]', pdp), b); view(b.dataset.view); }));
  $$('[data-size]', pdp).forEach((b) => b.addEventListener('click', () => { press($$('[data-size]', pdp), b); sync(); }));
  form.addEventListener('submit', (event) => { event.preventDefault(); add(Number(form.elements.id.value)); });
  const stage = $('[data-zoom]', pdp);
  stage.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse') return;
    const r = stage.getBoundingClientRect();
    stage.style.setProperty('--x', `${((e.clientX - r.left) / r.width) * 100}%`);
    stage.style.setProperty('--y', `${((e.clientY - r.top) / r.height) * 100}%`);
  });
  const bar = $('#sticky');
  new IntersectionObserver(([e]) => bar.classList.toggle('show', !e.isIntersecting && e.boundingClientRect.top < 0)).observe(form);
  $('button', bar).addEventListener('click', () => form.requestSubmit());
  $('[data-open-fit]').addEventListener('click', () => $('#fit-dialog').showModal());
  $('[data-use-size]').addEventListener('click', () => {
    const size = $('#fit-dialog .answer b').textContent;
    $(`[data-size="${size}"]`, pdp)?.click();
    $('#fit-dialog').close();
    say(`Size ${size} selected`);
  });
  sync();
}

/* ---------- size finder ---------- */
$$('[data-finder]').forEach((finder) => {
  const table = finder.nextElementSibling;
  const update = () => {
    const data = new FormData(finder);
    $$('input[type="range"]', finder).forEach((r) => (r.previousElementSibling.textContent = `${r.value} ${r.dataset.unit}`));
    const score = Number(data.get('weight')) + (Number(data.get('height')) - 170) * 0.5;
    const step = Math.min(3, (score < 62 ? 0 : score < 75 ? 1 : score < 90 ? 2 : 3) + Number(data.get('fit')));
    const size = ['S', 'M', 'L', 'XL'][step];
    $('.answer b', finder).textContent = size;
    $$('[data-row]', table).forEach((tr) => tr.classList.toggle('on', tr.dataset.row === size));
  };
  finder.addEventListener('input', update);
  update();
});

const seen = new IntersectionObserver((entries) => entries.forEach((e) => {
  if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target); }
}), { threshold: 0.08 });
$$('.reveal').forEach((el) => seen.observe(el));
