-- fix-adr-links.lua
--
-- Rewrites CHANGELOG links that point at the repo-root paths like
--   docs/adr/0006-versioning-strategy.md
-- into the Quarto-site-relative paths:
--   adr/0006-versioning-strategy.html
--
-- The CHANGELOG uses the GitHub-correct form so it reads cleanly on GitHub.
-- This filter makes the same links work inside the rendered Quarto site.

function Link(el)
  local href = el.target
  -- Match docs/adr/<slug>.md  (with optional leading ./ or ../)
  local slug = href:match("docs/adr/([^/]+%.md)$")
  if slug then
    slug = slug:gsub("%.md$", ".html")
    el.target = "adr/" .. slug
  end
  return el
end
