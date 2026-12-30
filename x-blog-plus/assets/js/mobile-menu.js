/**
 * Accessible Mobile Menu with Focus Trap & Dropdown Toggles
 *
 * Features:
 * - Topbar with logo and hamburger button
 * - Slide-in panel with close button and logo
 * - Dropdown toggle buttons with chevron icons injected for parent menu items
 * - Clean 2-way click toggle: 1st click opens submenu, 2nd click collapses submenu
 * - Smooth rotation on chevron icon
 * - Full keyboard accessibility (Tab, Shift+Tab, Escape, Arrow keys, Enter/Space)
 * - Focus trap: when menu is open, keyboard focus stays inside panel
 * - ARIA state management (aria-expanded, aria-controls, aria-label)
 * - Overlay backdrop closes menu on click
 * - Body scroll lock when menu is open
 * - Supports nested submenus at any depth
 */

(function () {
	'use strict';

	// Prevent duplicate script execution across multiple enqueues
	if (window.__wsmMobileMenuLoaded) {
		return;
	}
	window.__wsmMobileMenuLoaded = true;

	// Elements
	var menuBar   = document.getElementById('wsm-menu');
	var openBtn   = document.getElementById('mmenu-btn');
	var closeBtn  = document.getElementById('mmenu-close-btn');
	var panel     = document.getElementById('mobile-menu-panel');
	var overlay   = document.getElementById('mobile-menu-overlay');

	if (!menuBar || !openBtn || !panel) {
		return;
	}

	var isMenuOpen = false;

	// Chevron SVG (down arrow)
	var CHEVRON_SVG =
		'<svg class="toggle-icon" width="18" height="18" viewBox="0 0 24 24" ' +
		'fill="none" xmlns="http://www.w3.org/2000/svg" focusable="false">' +
		'<path d="M6 9l6 6 6-6" stroke="currentColor" stroke-width="2" ' +
		'stroke-linecap="round" stroke-linejoin="round"/></svg>';

	// -------------------------------------------------------
	// Focus-trap helpers
	// -------------------------------------------------------
	var FOCUSABLE_SELECTOR =
		'a[href]:not([disabled]):not([tabindex="-1"]), ' +
		'button:not([disabled]):not([tabindex="-1"]), ' +
		'textarea:not([disabled]):not([tabindex="-1"]), ' +
		'input:not([disabled]):not([tabindex="-1"]), ' +
		'select:not([disabled]):not([tabindex="-1"]), ' +
		'[tabindex]:not([tabindex="-1"])';

	function getFocusableElements() {
		if (!panel) return [];
		var all = panel.querySelectorAll(FOCUSABLE_SELECTOR);
		var visible = [];
		for (var i = 0; i < all.length; i++) {
			if (all[i].offsetParent !== null) {
				visible.push(all[i]);
			}
		}
		return visible;
	}

	function getDirectSubmenu(parentItem) {
		if (!parentItem) return null;
		var children = parentItem.children;
		for (var i = 0; i < children.length; i++) {
			var child = children[i];
			var tag = child.tagName ? child.tagName.toLowerCase() : '';
			if (tag === 'ul' || (child.classList && (child.classList.contains('sub-menu') || child.classList.contains('children')))) {
				return child;
			}
		}
		return null;
	}

	// -------------------------------------------------------
	// Inject dropdown toggle buttons
	// -------------------------------------------------------
	function injectDropdownToggles() {
		var parents = panel.querySelectorAll(
			'.menu-item-has-children, .page_item_has_children'
		);

		for (var i = 0; i < parents.length; i++) {
			// Skip if already has a toggle button
			if (parents[i].querySelector('.submenu-toggle')) {
				continue;
			}

			var link = parents[i].querySelector('a');
			if (!link) continue;

			// Get menu text for aria-label
			var menuText = link.textContent.trim();

			// Create toggle button
			var toggleBtn = document.createElement('button');
			toggleBtn.className = 'submenu-toggle';
			toggleBtn.setAttribute('type', 'button');
			toggleBtn.setAttribute('aria-expanded', 'false');
			toggleBtn.setAttribute('aria-label', 'Toggle ' + menuText + ' submenu');
			toggleBtn.innerHTML = CHEVRON_SVG;

			// Insert after the link (before sub-menu)
			link.insertAdjacentElement('afterend', toggleBtn);

			// Direct clean click toggle
			toggleBtn.addEventListener('click', handleToggleClick);

			// If parent link has empty/hash href, make clicking link also toggle submenu
			var href = link.getAttribute('href');
			if (!href || href === '#' || href === '#!' || href === '' || href.indexOf('javascript:') === 0) {
				link.style.cursor = 'pointer';
				(function (btn) {
					link.addEventListener('click', function (e) {
						e.preventDefault();
						e.stopPropagation();
						btn.click();
					});
				})(toggleBtn);
			}
		}
	}

	function handleToggleClick(e) {
		e.preventDefault();
		e.stopPropagation();

		var toggleBtn = e.currentTarget;
		var parentItem = toggleBtn.closest('.menu-item-has-children, .page_item_has_children') || toggleBtn.parentNode;
		if (!parentItem) return;

		var isOpen = parentItem.classList.contains('submenu-open');

		if (isOpen) {
			closeSubmenu(parentItem, toggleBtn);
		} else {
			closeSiblingSubmenus(parentItem);
			openSubmenu(parentItem, toggleBtn);
		}
	}

	function openSubmenu(parentItem, toggleBtn) {
		parentItem.classList.add('submenu-open', 'clicked');
		if (toggleBtn) {
			toggleBtn.setAttribute('aria-expanded', 'true');
			var link = parentItem.querySelector('a');
			var menuText = link ? link.textContent.trim() : '';
			toggleBtn.setAttribute('aria-label', 'Collapse ' + menuText + ' submenu');
		}

		var subMenu = getDirectSubmenu(parentItem);
		if (subMenu) {
			subMenu.style.display = 'block';
			subMenu.style.visibility = 'visible';
			subMenu.style.opacity = '1';
			subMenu.style.maxHeight = 'none';
		}
	}

	function closeSubmenu(parentItem, toggleBtn) {
		parentItem.classList.remove('submenu-open', 'clicked');
		if (toggleBtn) {
			toggleBtn.setAttribute('aria-expanded', 'false');
			var link = parentItem.querySelector('a');
			var menuText = link ? link.textContent.trim() : '';
			toggleBtn.setAttribute('aria-label', 'Expand ' + menuText + ' submenu');
		}

		var subMenu = getDirectSubmenu(parentItem);
		if (subMenu) {
			subMenu.style.display = 'none';
			subMenu.style.visibility = 'hidden';
			subMenu.style.opacity = '0';
			subMenu.style.maxHeight = '0';
		}

		// Also close any nested open submenus inside this branch
		var nestedOpen = parentItem.querySelectorAll('.submenu-open, .clicked');
		for (var i = 0; i < nestedOpen.length; i++) {
			var nestedItem = nestedOpen[i];
			nestedItem.classList.remove('submenu-open', 'clicked');
			var btn = nestedItem.querySelector('.submenu-toggle');
			if (btn) {
				btn.setAttribute('aria-expanded', 'false');
			}
			var nestedSub = getDirectSubmenu(nestedItem);
			if (nestedSub) {
				nestedSub.style.display = 'none';
				nestedSub.style.visibility = 'hidden';
				nestedSub.style.opacity = '0';
				nestedSub.style.maxHeight = '0';
			}
		}
	}

	function closeSiblingSubmenus(parentItem) {
		var parent = parentItem.parentNode;
		if (!parent) return;

		var children = parent.children;
		for (var i = 0; i < children.length; i++) {
			var sibling = children[i];
			if (sibling !== parentItem && sibling.classList && (sibling.classList.contains('submenu-open') || sibling.classList.contains('clicked'))) {
				var btn = sibling.querySelector('.submenu-toggle');
				closeSubmenu(sibling, btn);
			}
		}
	}

	function closeAllSubmenus() {
		var openItems = panel.querySelectorAll('.submenu-open, .clicked');
		for (var i = 0; i < openItems.length; i++) {
			var btn = openItems[i].querySelector('.submenu-toggle');
			closeSubmenu(openItems[i], btn);
		}
	}

	// -------------------------------------------------------
	// Open / Close / Toggle Menu
	// -------------------------------------------------------
	function openMenu() {
		isMenuOpen = true;

		// Visual state
		menuBar.classList.add('menu-open');
		panel.classList.add('panel-open');
		panel.setAttribute('aria-hidden', 'false');
		if (overlay) {
			overlay.classList.add('active');
			overlay.setAttribute('aria-hidden', 'false');
		}
		openBtn.setAttribute('aria-expanded', 'true');

		// Lock body scroll
		document.body.classList.add('mobile-menu-is-open');

		// Inject toggle buttons (idempotent)
		injectDropdownToggles();

		// Move focus to the close button
		if (closeBtn) {
			closeBtn.focus();
		}

		// Attach keyboard handler
		document.addEventListener('keydown', handleKeyDown);
	}

	function closeMenu() {
		isMenuOpen = false;

		// Visual state
		menuBar.classList.remove('menu-open');
		panel.classList.remove('panel-open');
		panel.setAttribute('aria-hidden', 'true');
		if (overlay) {
			overlay.classList.remove('active');
			overlay.setAttribute('aria-hidden', 'true');
		}
		openBtn.setAttribute('aria-expanded', 'false');

		// Unlock body scroll
		document.body.classList.remove('mobile-menu-is-open');

		// Collapse all sub-menus
		closeAllSubmenus();

		// Return focus to hamburger button
		openBtn.focus();

		// Detach keyboard handler
		document.removeEventListener('keydown', handleKeyDown);
	}

	function toggleMenu() {
		if (isMenuOpen) {
			closeMenu();
		} else {
			openMenu();
		}
	}

	// -------------------------------------------------------
	// Keyboard handler - focus trap + navigation
	// -------------------------------------------------------
	function handleKeyDown(e) {
		if (!isMenuOpen) return;

		var key = e.key;

		// Escape -> close menu
		if (key === 'Escape') {
			e.preventDefault();
			closeMenu();
			return;
		}

		// Tab / Shift+Tab -> trap focus inside panel
		if (key === 'Tab') {
			var focusable = getFocusableElements();
			if (focusable.length === 0) {
				e.preventDefault();
				return;
			}

			var first = focusable[0];
			var last  = focusable[focusable.length - 1];

			if (e.shiftKey) {
				if (document.activeElement === first) {
					e.preventDefault();
					last.focus();
				}
			} else {
				if (document.activeElement === last) {
					e.preventDefault();
					first.focus();
				}
			}
			return;
		}

		// Arrow keys for menu item navigation
		if (key === 'ArrowDown' || key === 'ArrowUp') {
			e.preventDefault();
			var focusable = getFocusableElements();
			var idx = -1;
			for (var i = 0; i < focusable.length; i++) {
				if (focusable[i] === document.activeElement) {
					idx = i;
					break;
				}
			}

			if (key === 'ArrowDown') {
				var next = idx < focusable.length - 1 ? idx + 1 : 0;
				focusable[next].focus();
			} else {
				var prev = idx > 0 ? idx - 1 : focusable.length - 1;
				focusable[prev].focus();
			}
			return;
		}

		// Home / End keys
		if (key === 'Home') {
			e.preventDefault();
			var focusable = getFocusableElements();
			if (focusable.length) focusable[0].focus();
			return;
		}
		if (key === 'End') {
			e.preventDefault();
			var focusable = getFocusableElements();
			if (focusable.length) focusable[focusable.length - 1].focus();
			return;
		}
	}

	// -------------------------------------------------------
	// Event bindings
	// -------------------------------------------------------

	// Hamburger button
	openBtn.addEventListener('click', function (e) {
		e.preventDefault();
		toggleMenu();
	});

	openBtn.addEventListener('keydown', function (e) {
		if (e.key === 'Enter' || e.key === ' ') {
			e.preventDefault();
			toggleMenu();
		}
	});

	// Close button inside panel
	if (closeBtn) {
		closeBtn.addEventListener('click', function (e) {
			e.preventDefault();
			closeMenu();
		});

		closeBtn.addEventListener('keydown', function (e) {
			if (e.key === 'Enter' || e.key === ' ') {
				e.preventDefault();
				closeMenu();
			}
		});
	}

	// Overlay click
	if (overlay) {
		overlay.addEventListener('click', function () {
			closeMenu();
		});
	}

	// Close on outside click (fallback)
	document.addEventListener('click', function (e) {
		if (!isMenuOpen) return;
		if (panel.contains(e.target) || openBtn.contains(e.target)) return;
		closeMenu();
	});

	// Close if window grows wider than mobile breakpoint
	window.addEventListener('resize', function () {
		if (window.innerWidth > 991 && isMenuOpen) {
			closeMenu();
		}
	});

	// Pre-inject toggles on load so DOM is ready immediately
	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', injectDropdownToggles);
	} else {
		injectDropdownToggles();
	}

})();
