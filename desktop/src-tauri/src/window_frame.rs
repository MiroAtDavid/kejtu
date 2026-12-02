//! Round the native frame while leaving the software WebKit view opaque.
use gtk::cairo::{Context, Operator, RectangleInt, Region};
use gtk::gdk::WindowState;
use gtk::prelude::{ObjectExt, WidgetExt};
use gtk::{glib, ApplicationWindow};
use std::f64::consts::{FRAC_PI_2, PI};

// Match --ke-window-radius in the accelerated frame, in logical pixels.
const RADIUS: i32 = 10;

fn outline(width: i32, height: i32) -> Region {
    let radius = RADIUS.min(width / 2).min(height / 2);
    let mut rows = Vec::with_capacity((2 * radius + 1) as usize);
    for y in 0..radius {
        let dy = f64::from(radius - y) - 0.5;
        let x = (f64::from(radius) - (f64::from(radius * radius) - dy * dy).sqrt()).round() as i32;
        for row in [y, height - 1 - y] {
            rows.push(RectangleInt::new(x, row, width - 2 * x, 1));
        }
    }
    rows.push(RectangleInt::new(0, radius, width, height - 2 * radius));
    Region::create_rectangles(&rows)
}

fn rounded(state: WindowState) -> bool {
    !state.intersects(WindowState::MAXIMIZED | WindowState::FULLSCREEN | WindowState::TILED)
}

fn clear_corners(cr: &Context, width: i32, height: i32) {
    let r = f64::from(RADIUS.min(width / 2).min(height / 2));
    if r == 0.0 {
        return;
    }
    let (w, h) = (f64::from(width), f64::from(height));
    cr.new_path();
    for (x, y, cx, cy, start) in [
        (0.0, 0.0, r, r, PI),
        (w, 0.0, w - r, r, -FRAC_PI_2),
        (w, h, w - r, h - r, 0.0),
        (0.0, h, r, h - r, FRAC_PI_2),
    ] {
        cr.move_to(x, y);
        cr.arc(cx, cy, r, start, start + FRAC_PI_2);
        cr.close_path();
    }
    cr.set_operator(Operator::Clear);
    let _ = cr.fill();
}

fn apply(window: &ApplicationWindow, state: WindowState, alpha: bool) {
    let size = (window.allocated_width(), window.allocated_height());
    let shape = rounded(state).then(|| outline(size.0, size.1));
    let blend = alpha && window.screen().is_some_and(|screen| screen.is_composited());
    window.shape_combine_region(if blend { None } else { shape.as_ref() });
    if blend {
        // The visual edge has partial pixel coverage. Keep the pointer hit
        // region separate so a transparent corner still clicks through.
        window.input_shape_combine_region(shape.as_ref());
        if let Some(surface) = window.window() {
            let (w, h) = size;
            let r = if rounded(state) {
                RADIUS.min(w / 2).min(h / 2)
            } else {
                0
            };
            let solid = Region::create_rectangles(&[
                RectangleInt::new(0, r, w, h - 2 * r),
                RectangleInt::new(r, 0, w - 2 * r, h),
            ]);
            surface.set_opaque_region(Some(&solid));
        }
    }
}

pub fn round_opaque(window: &ApplicationWindow) {
    if !window.display().supports_shapes() {
        return;
    }
    // Only the GTK top level needs an alpha channel. WebKit keeps its normal
    // opaque backing across partial repaints, including in software mode.
    let visual = window
        .screen()
        .filter(|s| s.is_composited())
        .and_then(|s| s.rgba_visual());
    let alpha = visual.is_some_and(|v| {
        if !window.is_realized() {
            window.set_visual(Some(&v));
        }
        window.visual().as_ref() == Some(&v)
    });
    if alpha {
        window.set_app_paintable(true);
        window.connect_closure(
            "draw",
            true,
            glib::closure_local!(|window: ApplicationWindow, cr: Context| -> bool {
                if window.screen().is_some_and(|s| s.is_composited())
                    && window.window().is_some_and(|s| rounded(s.state()))
                {
                    clear_corners(&cr, window.allocated_width(), window.allocated_height());
                }
                false
            }),
        );
    }
    let update = move |window: &ApplicationWindow| {
        if let Some(surface) = window.window() {
            apply(window, surface.state(), alpha);
        }
    };
    if alpha {
        window.connect_closure(
            "composited-changed",
            false,
            glib::closure_local!(move |window: ApplicationWindow| {
                update(&window);
                window.queue_draw();
            }),
        );
    }
    window.connect_realize(update);
    window.connect_size_allocate(move |window, _| update(window));
    window.connect_scale_factor_notify(update);
    window.connect_window_state_event(move |window, event| {
        apply(window, event.new_window_state(), alpha);
        window.queue_draw();
        gtk::glib::Propagation::Proceed
    });
    update(window);
}


