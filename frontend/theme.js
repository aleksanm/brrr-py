// The visitor's color theme, kept in localStorage. config/templates/base.html has an inline copy of the
// key and the light/dark rule that runs before first paint; keep the two in step.

export const THEME_STORAGE_KEY = 'theme';

const darkQuery = '(prefers-color-scheme: dark)';

function isTheme(value) {
    return value === 'light' || value === 'dark' || value === 'system';
}

// missing, unknown or unreadable (storage blocked) all mean "system"
function readStored() {
    try {
        const stored = localStorage.getItem(THEME_STORAGE_KEY);
        return isTheme(stored) ? stored : 'system';
    } catch {
        return 'system';
    }
}

// held in memory too, so a choice still applies to this page when storage is blocked
let current = readStored();

export function getTheme() {
    return current;
}

export function applyTheme() {
    const theme = getTheme();
    const dark =
        theme === 'dark' ||
        (theme === 'system' && matchMedia(darkQuery).matches);
    document.documentElement.classList.toggle('dark', dark);
}

export function setTheme(theme) {
    current = theme;
    try {
        localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
        // storage blocked: the choice lasts until the page is reloaded
    }
    applyTheme();
}

// once at start-up: re-apply (the inline script already did, so this is a no-op unless they disagree),
// follow OS changes while in System, and bind the header's Theme select if the page has one
export function initTheme() {
    applyTheme();
    matchMedia(darkQuery).addEventListener('change', () => {
        if (getTheme() === 'system') applyTheme();
    });

    const select = document.querySelector('select[aria-label="Theme"]');
    if (!select) return;
    select.value = getTheme();
    select.addEventListener('change', () => {
        if (isTheme(select.value)) setTheme(select.value);
    });
}
