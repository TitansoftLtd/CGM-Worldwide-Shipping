// A broken app logo on /app/desktop should look like an app with no logo, not like a
// broken image.
//
// The tile renders <img class="app-icon" src="{app_logo_url}">, and that value can be a
// list rather than a string (frappe/boot.py builds it from get_hooks, which returns
// one). frappe.utils.app_logo guards against that; the desktop page does not, so a tile
// can end up with a src that fetches nothing. Whatever the cause, the page already has a
// designed answer for a logo it does not have: a letter icon. This uses it.

frappe.provide("cgm_shipping.desktop");

cgm_shipping.desktop.fallback_icon = function (img) {
	if (!img || img.dataset.cgmFallbackApplied) return;
	if (!frappe.utils || typeof frappe.utils.desktop_icon !== "function") return;

	const container = img.closest(".icon-container");
	if (!container) return;

	// The tile's own caption is the better name; alt is the same text, minus any
	// translation the caption picked up.
	const tile = img.closest(".desktop-icon");
	const caption = tile && tile.querySelector(".icon-title");
	const label = (caption && caption.textContent.trim()) || img.getAttribute("alt") || "";
	if (!label) return;

	img.dataset.cgmFallbackApplied = "1";
	// Same arguments the tile template uses for an app that ships no logo.
	container.outerHTML = frappe.utils.desktop_icon(label, "gray", "md", "Solid");
};

// An image that failed before this ran reports itself as complete with no width.
cgm_shipping.desktop.sweep_broken_icons = function () {
	document.querySelectorAll("img.app-icon").forEach((img) => {
		if (img.complete && img.naturalWidth === 0) cgm_shipping.desktop.fallback_icon(img);
	});
};

// `error` does not bubble from an <img>, so it has to be caught on the way down.
document.addEventListener(
	"error",
	(event) => {
		const target = event.target;
		if (target && target.matches && target.matches("img.app-icon")) {
			cgm_shipping.desktop.fallback_icon(target);
		}
	},
	true
);

$(document).on("page-change", () => cgm_shipping.desktop.sweep_broken_icons());
$(() => cgm_shipping.desktop.sweep_broken_icons());
