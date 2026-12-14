# site/drafts/

Written, not published: `build.py` never reads this folder.

- `blog/`: the blog (its index, the post `core-no-git`, their French keys in `fr.json` with `nav_blog`, and their CSS in `docs.css`). The Director held the post back (PR 1358).
  To publish: move `blog/*.html` back to `src/blog/`, append `blog/docs.css` to `src/docs/docs.css`, merge `fr.json` into `src/fr.json`, restore `POSTS`, `blog_html`, `post_html`, the
  `blog/index.html` policy and the three "Blog" links of `src/body-1.html` and `src/docs/frame.html` (see the history before this commit), then
  the "Blog" sections of `traceabilite.md`. The post's date comes from `POSTS` (`{{DATE}}`).
