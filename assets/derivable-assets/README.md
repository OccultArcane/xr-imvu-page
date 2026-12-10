# Derivable assets: one list per product

The page is shared by every product and sits in an iframe on the shop, so the
product id in the iframe address picks the list:

    explore/original-merged.html?product=76742471   reads   assets/derivable-assets/76742471.txt

The id can also arrive as `?id=76742471` or as `#76742471`, in case the embed
builder writes it that way. The page reads its own address, so it does not need
to reach the page around the iframe.

On the shop, one product page carries:

```html
<iframe src="https://<account>.github.io/<repo>/explore/original-merged.html?product=76742471"
        width="100%" height="600" style="border:0" title="XR"></iframe>
```

A product without a list file shows no block at all, which is what a
non-derivable product should look like. Nothing needs to be changed in the
page for that: just leave the file out.

## The list

One picture per line, as a path, or as "path | name":

    assets/derivable-assets/76742471/wood-panel.webp | wood panel
    assets/derivable-assets/76742471/chain.png

- Blank lines and lines starting with `#` are skipped.
- Only picture files count: `.png .jpg .jpeg .webp .gif .avif`.
- A line that is not a picture is ignored.
- Without a name, the file name is used, without its extension.
- A path written from the site root (`assets/...`) or a bare one is read from
  the site; a full web address is used as it is.

## On GitHub Pages

The files are plain text and pictures, so nothing else is needed. Add the list
and its pictures, then point the product page's embed at
`...?product=<product id>`.
