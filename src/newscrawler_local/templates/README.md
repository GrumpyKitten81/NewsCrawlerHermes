# Newsletter templates

`newsletter.html.j2` is rendered with Jinja2 autoescaping. Content is additionally
sanitized with `nh3`, images and active content are removed, and HTTP(S) URLs are validated.
Templates, default configuration, and SQL migrations are delivered as package resources.
