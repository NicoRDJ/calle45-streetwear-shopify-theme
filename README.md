# Calle 45 · Shopify streetwear theme

A streetwear theme designed like a street poster. The garments were modelled and rendered in Blender.

> Concept project: the label, the products and the data are fictional.

![Preview](docs/preview.jpg)

## What is in it

- **Poster hero** where picking a colour reprints the garment and the giant type behind it, with a front and back flip
- **The drop** grid with colour swatches and one-tap add by size
- **Product page** with a gallery, hover zoom, variant picker, sold-out state and sticky buy bar
- **Bag drawer** on the Shopify Ajax cart, with a free shipping bar
- **Size finder** that suggests a size from height, weight and preferred fit

Product images from your store are not wired in yet: the theme shows the demo renders, named by product type and colour.

## Stack

Liquid · JavaScript · CSS · Blender (Cycles)

## Run it

```bash
shopify theme dev
```

To render the images again, see `tools/prints.js` and `tools/render.py`.

The screenshots were made with a local preview and a mocked cart. The theme has been checked with Shopify Theme Check, not run on a live store.
