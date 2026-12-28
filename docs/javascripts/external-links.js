// Open links to other websites in a new tab, the usual convention for external
// links. Internal links (same host, relative paths, anchors, mailto:/tel:) are
// left alone, as are links that already set a target (scripture-links.js sets
// its own for Bible references).
(function () {
    function markExternalLinks(root) {
        var here = window.location.hostname;
        root.querySelectorAll("a[href]").forEach(function (a) {
            if (a.target) return;
            var href = a.getAttribute("href") || "";
            if (!/^https?:\/\//i.test(href)) return;
            var host;
            try { host = new URL(href).hostname; } catch (e) { return; }
            if (host === here) return;
            a.target = "_blank";
            a.rel = (a.rel ? a.rel + " " : "") + "noopener";
        });
    }
    // Material's instant navigation re-renders the page without a load event;
    // document$ is its per-page signal. Fall back to DOMContentLoaded otherwise.
    if (window.document$ && typeof window.document$.subscribe === "function") {
        window.document$.subscribe(function () { markExternalLinks(document); });
    } else {
        document.addEventListener("DOMContentLoaded", function () { markExternalLinks(document); });
    }
})();
