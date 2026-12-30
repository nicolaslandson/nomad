<?php
/*This file is part of X blog child theme.

All functions of this file will be loaded before of parent theme functions.
Learn more at https://codex.wordpress.org/Child_Themes.

Note: this function loads the parent stylesheet before, then child theme stylesheet
(leave it in place unless you know what you are doing.)
*/

$x_blog_plus_theme = wp_get_theme();
if (!defined('X_BLOG_PLUS_VERSION')) {
	// Replace the version number of the theme on each release.
	define('X_BLOG_PLUS_VERSION', $x_blog_plus_theme->get('Version'));
}
function x_blog_plus_theme_setup()
{
	register_nav_menus(array(
		'top-menu' => esc_html__('Top menu', 'x-blog-plus'),
	));
}
add_action('after_setup_theme', 'x_blog_plus_theme_setup');

function x_blog_plus_fonts_url()
{
	$font_families = array(
		'Roboto+Slab:wght@400;700',
		'Lato:ital,wght@0,400;0,700;1,400;1,700',
	);

	$fonts_url = 'https://fonts.googleapis.com/css2?' . implode('&', array_map(function ($font) {
		return 'family=' . $font;
	}, $font_families)) . '&display=swap';

	return esc_url_raw($fonts_url);
}


function x_blog_plus_enqueue_child_styles()
{
	wp_enqueue_style('x-blog-plus-google-font', x_blog_plus_fonts_url(), array(), null);
	wp_enqueue_style('x-blog-plus-parent-style', get_template_directory_uri() . '/style.css', array('slicknav', 'xblog-google-font', 'xblog-style'), 'X_BLOG_PLUS_VERSION', 'all');
	wp_enqueue_style('x-blog-plus-main', get_stylesheet_directory_uri() . '/assets/css/main.css', array(), X_BLOG_PLUS_VERSION, 'all');
	wp_enqueue_script('x-blog-plus-main-js', get_stylesheet_directory_uri() . '/assets/js/xmain.js', array('jquery'), X_BLOG_PLUS_VERSION, true);
}
add_action('wp_enqueue_scripts', 'x_blog_plus_enqueue_child_styles');



if (!function_exists('x_blog_plus_posted_on')) :
	/**
	 * Prints HTML with meta information for the current post-date/time and author.
	 */
	function x_blog_plus_posted_on()
	{

		$xblog_plus_posts_date = get_theme_mod('xblog_plus_posts_date', 'both');

		$time_string = '<time class="entry-date published updated" datetime="%1$s">%2$s</time>';
		if (get_the_time('U') !== get_the_modified_time('U') && ($xblog_plus_posts_date == 'both')) {
			$time_string = '<time class="entry-date published" datetime="%1$s">%2$s</time><time class="updated" datetime="%3$s">%4$s</time>';
			$time_string = sprintf(
				$time_string,
				esc_attr(get_the_date('c')),
				esc_html(get_the_date()) . ' | ',
				esc_attr(get_the_modified_date('c')),
				esc_html(get_the_modified_date())
			);
		} elseif ($xblog_plus_posts_date == 'publish') {
			$time_string = sprintf(
				$time_string,
				esc_attr(get_the_date('c')),
				esc_html(get_the_date()),
				'',
				''
			);
		} elseif ($xblog_plus_posts_date == 'update') {
			$time_string = sprintf(
				$time_string,
				esc_attr(get_the_modified_date('c')),
				esc_html(get_the_modified_date()),
				'',
				''
			);
		} else {
			$time_string = sprintf(
				$time_string,
				esc_attr(get_the_date('c')),
				esc_html(get_the_date()),
				'',
				''
			);
		}

		$posted_on = sprintf(
			/* translators: %s: post date. */
			esc_html_x('- %s', 'post date', 'x-blog-plus'),
			'<a href="' . esc_url(get_permalink()) . '" rel="bookmark">' . $time_string . '</a>'
		);

		$byline = sprintf(
			/* translators: %s: post author. */
			esc_html_x('- %s', 'post author', 'x-blog-plus'),
			'<span class="author vcard"><a class="url fn n" href="' . esc_url(get_author_posts_url(get_the_author_meta('ID'))) . '">' . esc_html(get_the_author()) . '</a></span>'
		);
		if ($xblog_plus_posts_date !== 'hide') {
			echo '<span class="posted-on"><i class="fa fa-clock-o"></i>' . wp_kses_post($posted_on) . '</span>';
		}
		echo '<span class="byline"> <i class="fa fa-user-circle"></i>' . wp_kses_post($byline) . '</span>';

		if (!is_single() && !post_password_required() && (comments_open() || get_comments_number())) {
			echo '<span class="comments-link"><i class="fa fa-comment"></i> ';
			comments_popup_link(
				sprintf(
					wp_kses(
						/* translators: %s: post title */
						__('comment <span class="screen-reader-text"> on %s</span>', 'x-blog-plus'),
						array(
							'span' => array(
								'class' => array(),
							),
						)
					),
					get_the_title()
				)
			);
			echo '</span>';
		}
	}
endif;

/**
 * Customizer additions.
 */
require get_stylesheet_directory() . '/inc/customizer.php';


if (!function_exists('x_blog_plus_inline_css')) :
	function x_blog_plus_inline_css()
	{
		$xblog_plus_grid_height = get_theme_mod('xblog_plus_grid_height', 750);
		$xblog_plus_posts_image = get_theme_mod('xblog_plus_posts_image', '1');
		$xblog_plus_posts_blank_image = get_theme_mod('xblog_plus_posts_blank_image', '1');
		$style = '';
		if ($xblog_plus_posts_image == '1' && $xblog_plus_posts_blank_image == '1') {
			if ($xblog_plus_grid_height != 750) {
				$style .= '.site-main article.xgrid-item{min-height:' . esc_attr($xblog_plus_grid_height) . 'px}';
			}
		}
		if ($xblog_plus_posts_image != '1') {
			$style .= '.site-main article.xgrid-item{min-height:auto;padding-bottom:30px;}';
		}


		wp_add_inline_style('x-blog-plus-main', $style);
	}
	add_action('wp_enqueue_scripts', 'x_blog_plus_inline_css');
endif;

/**
 * Register widget area for x-blog-plus (Theme Check requirement)
 */
function x_blog_plus_widgets_init()
{
	if (!is_registered_sidebar('sidebar-1')) {
		register_sidebar(array(
			'name'          => esc_html__('Sidebar', 'x-blog-plus'),
			'id'            => 'sidebar-1',
			'description'   => esc_html__('Add widgets here.', 'x-blog-plus'),
			'before_widget' => '<section id="%1$s" class="widget %2$s">',
			'after_widget'  => '</section>',
			'before_title'  => '<h2 class="widget-title">',
			'after_title'   => '</h2>',
		));
	}
}
add_action('widgets_init', 'x_blog_plus_widgets_init', 20);


/**
 * Fallback menu for X Blog Plus
 * Limits fallback menu display to a maximum of 7 items (Home + up to 6 published pages)
 * to prevent header layout break when no custom menu is assigned.
 *
 * @param array|object $args Arguments passed from wp_nav_menu.
 */
function x_blog_plus_menu_fallback($args = array())
{
	$menu_id = is_array($args) && isset($args['menu_id']) ? $args['menu_id'] : (is_object($args) && isset($args->menu_id) ? $args->menu_id : 'x-blog-plus-menu');
	$menu_class = is_array($args) && isset($args['menu_class']) ? $args['menu_class'] : (is_object($args) && isset($args->menu_class) ? $args->menu_class : 'x-blog-plus-menu');

	$menu = '<ul id="' . esc_attr($menu_id) . '" class="' . esc_attr($menu_class) . '">';

	// 1. Add Home link as first item
	$home_current = (is_front_page() || is_home()) ? ' current-menu-item' : '';
	$menu .= '<li class="menu-item menu-item-home' . $home_current . '"><a href="' . esc_url(home_url('/')) . '">' . esc_html__('Home', 'x-blog-plus') . '</a></li>';

	// 2. Query up to 6 published pages, excluding static front page if configured
	$exclude_ids = array();
	$front_page_id = (int) get_option('page_on_front');
	if ($front_page_id > 0) {
		$exclude_ids[] = $front_page_id;
	}

	$pages = get_pages(array(
		'number'      => 6,
		'sort_column' => 'menu_order, post_title',
		'sort_order'  => 'ASC',
		'post_status' => 'publish',
		'exclude'     => $exclude_ids,
	));

	if (!empty($pages)) {
		foreach ($pages as $page) {
			$page_current = (is_page($page->ID)) ? ' current-menu-item' : '';
			$menu .= '<li class="menu-item menu-item-type-post_type menu-item-object-page' . $page_current . '"><a href="' . esc_url(get_permalink($page->ID)) . '">' . esc_html($page->post_title) . '</a></li>';
		}
	}

	$menu .= '</ul>';

	echo $menu;
}

/**
 * Accessible Offcanvas Hamburger Mobile Menu (from Wowmart Framework)
 */
/**
 * Accessible Offcanvas Hamburger Mobile Menu (from Wowmart Framework)
 */
/**
 * Accessible Offcanvas Hamburger Mobile Menu (from Wowmart Framework)
 */
/**
 * Accessible Offcanvas Hamburger Mobile Menu (from Wowmart Framework)
 */
function x_blog_plus_mobile_menu_output()
{
?>
	<div id="wsm-menu" class="mobile-menu-bar wsm-menu">
		<div class="container">
			<div class="mobile-topbar">
				<div class="mobile-topbar-logo">
					<?php
					if (function_exists('has_custom_logo') && has_custom_logo()) {
						the_custom_logo();
					} else {
					?>
						<a href="<?php echo esc_url(home_url('/')); ?>" class="mobile-site-title" rel="home">
							<?php bloginfo('name'); ?>
						</a>
					<?php } ?>
				</div>
				<button id="mmenu-btn" class="menu-btn" aria-expanded="false" aria-controls="mobile-menu-panel" aria-label="<?php esc_attr_e('Open mobile menu', 'x-blog-plus'); ?>">
					<span class="mopen" aria-hidden="true">
						<svg class="hamburger-icon" width="26" height="26" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" focusable="false">
							<path d="M3 12h18M3 6h18M3 18h18" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
						</svg>
					</span>
					<span class="mclose" aria-hidden="true">
						<svg class="close-icon" width="26" height="26" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" focusable="false">
							<path d="M18 6L6 18M6 6l12 12" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
						</svg>
					</span>
					<span class="sr-only"><?php esc_html_e('Menu', 'x-blog-plus'); ?></span>
				</button>
			</div>
		</div>

		<!-- Overlay backdrop -->
		<div id="mobile-menu-overlay" class="mobile-menu-overlay" aria-hidden="true"></div>

		<!-- Slide-in menu panel -->
		<nav id="mobile-menu-panel" class="mobile-menu-panel" role="navigation" aria-label="<?php esc_attr_e('Mobile Menu', 'x-blog-plus'); ?>" aria-hidden="true">
			<div class="mobile-panel-header">
				<div class="mobile-panel-logo">
					<?php
					if (function_exists('has_custom_logo') && has_custom_logo()) {
						the_custom_logo();
					} else {
					?>
						<a href="<?php echo esc_url(home_url('/')); ?>" class="mobile-site-title" rel="home">
							<?php bloginfo('name'); ?>
						</a>
					<?php } ?>
				</div>
				<button id="mmenu-close-btn" class="menu-close-btn" aria-label="<?php esc_attr_e('Close mobile menu', 'x-blog-plus'); ?>">
					<svg width="22" height="22" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" focusable="false">
						<path d="M18 6L6 18M6 6l12 12" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" />
					</svg>
				</button>
			</div>
			<div id="mobile-navigation" class="mobile-navigation">
				<?php
				wp_nav_menu(array(
					'theme_location' => 'menu-1',
					'menu_id'        => 'wsm-menu-ul',
					'menu_class'     => 'wsm-menu-has',
					'container'      => false,
					'fallback_cb'    => 'x_blog_plus_menu_fallback',
				));
				?>
			</div>
		</nav>
	</div>

<?php
}
add_action('x_blog_plus_mobile_menu', 'x_blog_plus_mobile_menu_output');

/**
 * Enqueue Accessible Offcanvas Hamburger Mobile Menu styles & script
 */
function x_blog_plus_enqueue_mobile_menu()
{
	wp_enqueue_style('x-blog-plus-mobile-menu-custom', get_stylesheet_directory_uri() . '/assets/css/mobile-menu.css', array(), wp_get_theme()->get('Version'));
	wp_enqueue_script('x-blog-plus-mobile-menu-custom', get_stylesheet_directory_uri() . '/assets/js/mobile-menu.js', array(), wp_get_theme()->get('Version'), true);
}
add_action('wp_enqueue_scripts', 'x_blog_plus_enqueue_mobile_menu', 20);
