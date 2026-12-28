(() => {
    const tableBody = document.getElementById("stationsTableBody");
    const countValue = document.getElementById("stationsCount");

    function t(key, fallback) {
        return window.I18n ? window.I18n.t(key, fallback) : fallback;
    }

    function escapeHtml(value) {
        return String(value ?? "")
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#39;");
    }

    const DASH = '<span class="text-muted">-</span>';

    function dateText(value) {
        return value ? escapeHtml(value) : DASH;
    }

    // The API already rounds to 0.1°; keep one decimal so 42.0 does not show as 42.
    function coordText(value) {
        const number = Number(value);
        return Number.isFinite(number) ? number.toFixed(1) : DASH;
    }

    // Phone cards fold dates and coordinates under the settlement; the desktop table has columns.
    function mobileMeta(station) {
        const open = t("stations_public.table.open_date", "Opening date");
        const close = t("stations_public.table.close_date", "Closing date");
        return `
            <div class="station-meta">
                <span><i class="fa-solid fa-location-dot" aria-hidden="true"></i> ${coordText(station.latitude)}, ${coordText(station.longitude)}</span>
                <span>${escapeHtml(open)}: <strong>${dateText(station.open_date)}</strong></span>
                ${station.close_date ? `<span>${escapeHtml(close)}: <strong>${dateText(station.close_date)}</strong></span>` : ""}
            </div>`;
    }

    function renderPlaceholder(icon, message) {
        tableBody.innerHTML = `
            <tr class="published-placeholder-row">
                <td colspan="6">
                    <i class="fa-solid ${icon} d-block mb-2" aria-hidden="true"></i>
                    ${escapeHtml(message)}
                </td>
            </tr>`;
    }

    function renderRows(items) {
        tableBody.innerHTML = items
            .map(
                (station) => `
                <tr>
                    <td class="stations-col-code"><span class="station-code">${escapeHtml(station.station_code)}</span></td>
                    <td class="stations-col-open">${dateText(station.open_date)}</td>
                    <td class="stations-col-close">${dateText(station.close_date)}</td>
                    <td class="stations-col-location">
                        <div class="published-location">${station.location ? escapeHtml(station.location) : DASH}</div>
                        ${mobileMeta(station)}
                    </td>
                    <td class="stations-col-coord">${coordText(station.latitude)}</td>
                    <td class="stations-col-coord">${coordText(station.longitude)}</td>
                </tr>`
            )
            .join("");
    }

    async function loadStations() {
        try {
            const response = await fetch("/api/published_stations/", {
                headers: { Accept: "application/json" },
            });
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            const data = await response.json();
            const items = Array.isArray(data.items) ? data.items : [];
            countValue.textContent = Number(data.total) || items.length;
            if (!items.length) {
                renderPlaceholder("fa-satellite-dish", t("stations_public.empty", "No published stations yet."));
                return;
            }
            renderRows(items);
        } catch (error) {
            console.error("Failed to load published stations:", error);
            countValue.textContent = "–";
            renderPlaceholder(
                "fa-triangle-exclamation",
                t("stations_public.error", "Could not load seismic stations.")
            );
        }
    }

    document.addEventListener("DOMContentLoaded", loadStations);
})();
