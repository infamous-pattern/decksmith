//! Smooth key captions using bundled, unmodified OFL font outlines.
#![allow(dead_code)] // Legacy drawing helpers are also used by standalone examples.
#[derive(Clone, Copy)]
pub struct Typography {
    pub font: u8,
    pub scale: f32,
}
impl Default for Typography {
    fn default() -> Self {
        Self { font: 0, scale: 1. }
    }
}
use skrifa::{
    FontRef, MetadataProvider,
    instance::Size,
    outline::{DrawSettings, OutlinePen},
};
use tiny_skia::{Color, FillRule, Paint, PathBuilder, Pixmap, Rect, Stroke, StrokeDash, Transform};
struct Pen {
    path: PathBuilder,
    x: f32,
    y: f32,
}
impl OutlinePen for Pen {
    fn move_to(&mut self, x: f32, y: f32) {
        self.path.move_to(self.x + x, self.y - y);
    }
    fn line_to(&mut self, x: f32, y: f32) {
        self.path.line_to(self.x + x, self.y - y);
    }
    fn quad_to(&mut self, cx: f32, cy: f32, x: f32, y: f32) {
        self.path
            .quad_to(self.x + cx, self.y - cy, self.x + x, self.y - y);
    }
    fn curve_to(&mut self, cx: f32, cy: f32, dx: f32, dy: f32, x: f32, y: f32) {
        self.path.cubic_to(
            self.x + cx,
            self.y - cy,
            self.x + dx,
            self.y - dy,
            self.x + x,
            self.y - y,
        );
    }
    fn close(&mut self) {
        self.path.close();
    }
}
pub fn draw(rgb: &mut [u8], label: &str, anchor: u8, artwork: bool, backing: bool, color: [u8; 3]) {
    draw_styled(
        rgb,
        label,
        anchor,
        artwork,
        backing,
        color,
        Typography::default(),
    );
}
pub fn draw_styled(
    rgb: &mut [u8],
    label: &str,
    anchor: u8,
    artwork: bool,
    backing: bool,
    color: [u8; 3],
    typography: Typography,
) {
    draw_canvas(
        rgb,
        label,
        color,
        Canvas {
            left_aligned: false,
            width: 120,
            height: 120,
            anchor,
            size: (if artwork { 24.0 } else { 34.0 }) * typography.scale,
            font: typography.font,
            weight: 700.0,
            wrap: true,
            backing: artwork && backing,
        },
    );
}

const MONITOR_FONT: u8 = 12;

pub fn draw_monitor(
    rgb: &mut [u8],
    captions: [String; 2],
    label_visible: bool,
    label_below: bool,
    color: [u8; 3],
    bold: bool,
) {
    let [first, second] = captions;
    let (top, height) = monitor_area(label_visible, label_below);
    let size = if second.is_empty() {
        height
    } else {
        height / 2
    };
    for (index, caption) in [first, second].iter().enumerate() {
        if caption.is_empty() {
            break;
        }
        let start = (top + index * size) * 120 * 3;
        draw_canvas(
            &mut rgb[start..start + size * 120 * 3],
            caption,
            color,
            Canvas {
                left_aligned: false,
                width: 120,
                height: size,
                anchor: 1,
                size: if size <= 36 { 18.0 } else { 28.0 },
                backing: true,
                font: MONITOR_FONT,
                weight: monitor_weight(bold),
                wrap: false,
            },
        );
    }
}

fn monitor_area(label_visible: bool, label_below: bool) -> (usize, usize) {
    match (label_visible, label_below) {
        (true, true) => (0, 72),
        (true, false) => (48, 72),
        _ => (0, 120),
    }
}

pub(crate) struct MonitorPlot<'a> {
    pub history: &'a [[u64; 2]],
    pub distribution: bool,
    pub sample_window: usize,
    pub ceiling: u64,
}

pub(crate) fn draw_monitor_chart(
    rgb: &mut [u8],
    captions: [String; 2],
    plot_data: MonitorPlot<'_>,
    (label_visible, label_below): (bool, bool),
    color: Option<[u8; 3]>,
    bold: bool,
) {
    let MonitorPlot {
        history,
        distribution,
        sample_window,
        ceiling,
    } = plot_data;
    let colors = monitor_series_colors(color);
    let network = !captions[1].is_empty();
    let series_count = if network { 2 } else { 1 };
    let (top, height) = monitor_area(label_visible, label_below);
    let footer = if network { 32 } else { 24 };
    let plot_height = height - footer - 4;
    let mut plot = Pixmap::new(104, plot_height as u32).expect("nonempty monitor chart");
    plot.fill(Color::from_rgba8(18, 28, 37, 255));
    let axis = (plot_height - 4) as f32;
    let mut paint = Paint::default();
    paint.set_color_rgba8(58, 75, 86, 255);
    let baseline = Rect::from_xywh(4., axis, 96., 1.).unwrap();
    plot.fill_rect(baseline, &paint, Transform::identity(), None);

    for (series, color) in colors.iter().take(series_count).enumerate() {
        paint.set_color_rgba8(color[0], color[1], color[2], 255);
        if distribution {
            let bins = histogram(history, series, ceiling);
            for (index, count) in bins.into_iter().enumerate() {
                if count == 0 {
                    continue;
                }
                let step = 96. / bins.len() as f32;
                let width = (step - 3.) / series_count as f32;
                let x = 4. + index as f32 * step + series as f32 * width;
                let bar_height = ((axis - 4.) * count as f32 / history.len() as f32).max(1.);
                let bar = Rect::from_xywh(x, axis - bar_height, width, bar_height).unwrap();
                plot.fill_rect(bar, &paint, Transform::identity(), None);
            }
        } else {
            let mut trace = PathBuilder::new();
            for (i, sample) in history.iter().enumerate() {
                let slot = sample_window - history.len() + i;
                let x = 4. + 96. * slot as f32 / (sample_window - 1) as f32;
                let y = axis - (axis - 4.) * (sample[series] as f64 / ceiling as f64) as f32;
                if i == 0 {
                    if history.len() == 1 {
                        let dot = Rect::from_xywh(x - 2., y - 2., 4., 4.).unwrap();
                        plot.fill_rect(dot, &paint, Transform::identity(), None);
                    }
                    trace.move_to(x, y);
                } else {
                    trace.line_to(x, y);
                }
            }
            if let Some(trace) = trace.finish() {
                paint.anti_alias = true;
                let stroke = Stroke {
                    width: if series == 0 { 2.5 } else { 1.8 },
                    dash: if series == 0 {
                        None
                    } else {
                        StrokeDash::new(vec![4.0, 3.0], 0.0)
                    },
                    ..Default::default()
                };
                plot.stroke_path(&trace, &paint, &stroke, Transform::identity(), None);
            }
        }
    }
    for (index, pixel) in plot.pixels().iter().enumerate() {
        let pos = ((top + 2 + index / 104) * 120 + 8 + index % 104) * 3;
        rgb[pos..pos + 3].copy_from_slice(&[pixel.red(), pixel.green(), pixel.blue()]);
    }
    let row_height = footer / series_count;
    for (row, caption) in captions.iter().take(series_count).enumerate() {
        let start = (top + height - footer + row * row_height) * 120 * 3;
        draw_canvas(
            &mut rgb[start..start + row_height * 120 * 3],
            caption,
            colors[row],
            Canvas {
                left_aligned: false,
                width: 120,
                height: row_height,
                anchor: 1,
                size: if network { 14. } else { 19. },
                backing: true,
                font: MONITOR_FONT,
                weight: monitor_weight(bold),
                wrap: false,
            },
        );
    }
}

fn monitor_weight(bold: bool) -> f32 {
    if bold { 750.0 } else { 500.0 }
}

fn monitor_series_colors(color: Option<[u8; 3]>) -> [[u8; 3]; 2] {
    const CYAN: [u8; 3] = [97, 231, 204];
    const AMBER: [u8; 3] = [255, 195, 105];
    let Some(primary) = color else {
        return [CYAN, AMBER];
    };
    let distance = |accent: [u8; 3]| {
        primary
            .into_iter()
            .zip(accent)
            .map(|(a, b)| (i32::from(a) - i32::from(b)).pow(2))
            .sum::<i32>()
    };
    let secondary = if distance(AMBER) >= distance(CYAN) {
        AMBER
    } else {
        CYAN
    };
    [primary, secondary]
}

fn histogram(history: &[[u64; 2]], series: usize, ceiling: u64) -> [usize; 5] {
    let mut bins = [0; 5];
    for sample in history {
        let bin = (u128::from(sample[series]) * bins.len() as u128 / u128::from(ceiling))
            .min(bins.len() as u128 - 1) as usize;
        bins[bin] += 1;
    }
    bins
}

pub fn draw_strip(rgb: &mut [u8], label: &str, anchor: u8, color: [u8; 3]) {
    draw_strip_styled(rgb, label, anchor, color, Typography::default());
}
pub fn draw_strip_styled(
    rgb: &mut [u8],
    label: &str,
    anchor: u8,
    color: [u8; 3],
    typography: Typography,
) {
    draw_canvas(
        rgb,
        label,
        color,
        Canvas {
            left_aligned: false,
            width: 200,
            height: 100,
            anchor,
            size: 24.0 * typography.scale,
            font: typography.font,
            weight: 700.0,
            wrap: true,
            backing: false,
        },
    );
}

/// Gauge values occupy the right-hand column, clear of both arcs and the title.
pub fn draw_gauge_value(rgb: &mut [u8], label: &str, color: [u8; 3], typography: Typography) {
    for (text, top, height, size) in if label.ends_with(" Live") {
        vec![
            ("Live", 38, 30, 24.),
            (label.trim_end_matches(" Live"), 69, 23, 18.),
        ]
    } else if label == "No Audio" {
        vec![("No", 37, 27, 24.), ("Audio", 64, 27, 24.)]
    } else {
        vec![(label, 35, 57, 24.)]
    } {
        let mut column = Vec::with_capacity(81 * height * 3);
        for y in top..top + height {
            column.extend_from_slice(&rgb[(y * 200 + 119) * 3..(y * 200 + 200) * 3]);
        }
        draw_canvas(
            &mut column,
            text,
            color,
            Canvas {
                left_aligned: false,
                width: 81,
                height,
                anchor: 1,
                size: size * typography.scale,
                font: typography.font,
                weight: 700.0,
                wrap: true,
                backing: false,
            },
        );
        for y in 0..height {
            rgb[((top + y) * 200 + 119) * 3..((top + y) * 200 + 200) * 3]
                .copy_from_slice(&column[y * 81 * 3..(y + 1) * 81 * 3]);
        }
    }
}

/// Start titles at x=44, leaving a consistent gap after the 36-pixel icon area.
#[allow(dead_code)] // The key-only caption example does not use audio titles.
pub fn draw_strip_audio_title(rgb: &mut [u8], label: &str) {
    draw_strip_title_styled(rgb, label, [240, 230, 215], Typography::default());
}
pub fn draw_strip_title_styled(
    rgb: &mut [u8],
    label: &str,
    color: [u8; 3],
    typography: Typography,
) {
    let mut title = Vec::with_capacity(164 * 100 * 3);
    for y in 0..100 {
        title.extend_from_slice(&rgb[(y * 200 + 36) * 3..(y * 200 + 200) * 3]);
    }
    draw_canvas(
        &mut title,
        label,
        color,
        Canvas {
            left_aligned: true,
            width: 164,
            height: 100,
            anchor: 0,
            size: 24. * typography.scale,
            font: typography.font,
            weight: 700.0,
            wrap: true,
            backing: false,
        },
    );
    for y in 0..34 {
        rgb[(y * 200 + 36) * 3..(y * 200 + 200) * 3]
            .copy_from_slice(&title[y * 164 * 3..(y + 1) * 164 * 3]);
    }
}

struct Canvas {
    left_aligned: bool,
    width: usize,
    height: usize,
    anchor: u8,
    size: f32,
    backing: bool,
    font: u8,
    weight: f32,
    wrap: bool,
}
fn draw_canvas(rgb: &mut [u8], label: &str, color: [u8; 3], canvas: Canvas) {
    let Canvas {
        left_aligned,
        width,
        height: canvas_height,
        anchor,
        size: initial_size,
        backing,
        font: font_kind,
        weight,
        wrap,
    } = canvas;
    let converted;
    let label = if font_kind == 13 {
        converted = decorative_runes(label);
        converted.as_str()
    } else {
        label
    };
    let bytes = font_bytes(font_kind);
    let font = FontRef::new(bytes).expect("valid bundled font");
    let location = font.axes().location([("wght", weight)]);
    let outlines = font.outline_glyphs();
    let charmap = font.charmap();
    // Keep ordinary text in the selected font, using bundled Noto Emoji outlines
    // only for missing symbols. No system fonts or runtime downloads are needed.
    let fallback = FontRef::new(include_bytes!("../../../assets/fonts/NotoEmoji[wght].ttf"))
        .expect("valid bundled emoji font");
    let fallback_location = fallback.axes().location([("wght", weight)]);
    let fallback_outlines = fallback.outline_glyphs();
    let fallback_charmap = fallback.charmap();
    let glyph = |c| {
        charmap
            .map(c)
            .filter(|id| id.to_u32() != 0)
            .map(|id| (id, false))
            .or_else(|| {
                fallback_charmap
                    .map(c)
                    .filter(|id| id.to_u32() != 0)
                    .map(|id| (id, true))
            })
    };
    let mut rendered = String::with_capacity(label.len());
    let mut in_missing_sequence = false;
    for c in label.chars() {
        if matches!(c as u32, 0x200d | 0xfe00..=0xfe0f | 0xe0100..=0xe01ef | 0xe0020..=0xe007f | 0x1f3fb..=0x1f3ff)
        {
            // These sequence controls must not acquire a standalone glyph. This
            // outline path does not perform emoji ligature or color shaping.
            continue;
        }
        if glyph(c).is_some() {
            rendered.push(c);
            in_missing_sequence = false;
        } else if !in_missing_sequence {
            rendered.push('?');
            in_missing_sequence = true;
        }
    }
    let label = rendered.as_str();
    let measure = |text: &str| {
        let metrics = font.glyph_metrics(Size::new(initial_size), &location);
        let fallback_metrics = fallback.glyph_metrics(Size::new(initial_size), &fallback_location);
        text.chars()
            .filter_map(&glyph)
            .map(|(id, emoji)| {
                if emoji {
                    fallback_metrics.advance_width(id).unwrap_or(0.0)
                } else {
                    metrics.advance_width(id).unwrap_or(0.0)
                }
            })
            .sum::<f32>()
    };
    let split = if wrap && width == 120 && measure(label) > (width - 16) as f32 {
        label
            .match_indices(' ')
            .filter(|(i, _)| !label[..*i].trim().is_empty() && !label[*i + 1..].trim().is_empty())
            .min_by(|(a, _), (b, _)| {
                measure(label[..*a].trim())
                    .max(measure(label[*a + 1..].trim()))
                    .total_cmp(&measure(label[..*b].trim()).max(measure(label[*b + 1..].trim())))
            })
            .map(|(i, _)| i)
    } else {
        None
    };
    let lines = match split {
        Some(i) => vec![label[..i].trim(), label[i + 1..].trim()],
        None => vec![label],
    };
    let mut size = initial_size;
    let path = loop {
        let mut pen = Pen {
            path: PathBuilder::new(),
            x: 0.0,
            y: 0.0,
        };
        let metrics = font.glyph_metrics(Size::new(size), &location);
        let fallback_metrics = fallback.glyph_metrics(Size::new(size), &fallback_location);
        let advance_width = |id, emoji| {
            if emoji {
                fallback_metrics.advance_width(id).unwrap_or(0.0)
            } else {
                metrics.advance_width(id).unwrap_or(0.0)
            }
        };
        for (line_index, line) in lines.iter().enumerate() {
            let advance = line
                .chars()
                .filter_map(&glyph)
                .map(|(id, emoji)| advance_width(id, emoji))
                .sum::<f32>();
            pen.x = -advance / 2.0;
            pen.y = line_index as f32 * size * 1.12;
            for c in line.chars() {
                if let Some((id, emoji)) = glyph(c) {
                    let outline = if emoji {
                        fallback_outlines.get(id)
                    } else {
                        outlines.get(id)
                    };
                    if let Some(outline) = outline {
                        outline
                            .draw(
                                DrawSettings::unhinted(
                                    Size::new(size),
                                    if emoji { &fallback_location } else { &location },
                                ),
                                &mut pen,
                            )
                            .expect("valid bundled outline");
                    }
                    pen.x += advance_width(id, emoji);
                }
            }
        }
        let Some(path) = pen.path.finish() else {
            return;
        };
        if path.bounds().width() <= (width - 16) as f32
            && path.bounds().height()
                <= (if lines.len() > 1 { 80.0f32 } else { 40.0 })
                    .min(canvas_height.saturating_sub(4) as f32)
        {
            break path;
        }
        size -= 0.5;
        if size < 3.0 {
            return;
        }
    };
    let bounds = path.bounds();
    let height = bounds.height();
    let left = if left_aligned {
        8.0
    } else {
        (width as f32 - bounds.width()) / 2.0
    };
    let top = match anchor {
        0 => 8.0,
        2 => canvas_height as f32 - 8.0 - height,
        _ => (canvas_height as f32 - height) / 2.0,
    };
    if backing {
        for y in (top as usize).saturating_sub(3)
            ..((top + height).ceil() as usize + 3).min(canvas_height)
        {
            for x in 4..width - 4 {
                for channel in &mut rgb[(y * width + x) * 3..(y * width + x) * 3 + 3] {
                    *channel /= 3;
                }
            }
        }
    }
    let mut pixels = Pixmap::new(width as u32, canvas_height as u32).unwrap();
    let mut paint = Paint::default();
    paint.set_color_rgba8(color[0], color[1], color[2], 255);
    paint.anti_alias = true;
    pixels.fill_path(
        &path,
        &paint,
        FillRule::Winding,
        Transform::from_translate(left - bounds.left(), top - bounds.top()),
        None,
    );
    for (index, pixel) in pixels.pixels().iter().enumerate() {
        let alpha = u16::from(pixel.alpha());
        for (channel, source) in [pixel.red(), pixel.green(), pixel.blue()]
            .into_iter()
            .enumerate()
        {
            rgb[index * 3 + channel] = (u16::from(source)
                + (u16::from(rgb[index * 3 + channel]) * (255 - alpha) + 127) / 255)
                .min(255) as u8;
        }
    }
}

fn font_bytes(kind: u8) -> &'static [u8] {
    match kind {
        1 => include_bytes!("../../../assets/fonts/LiberationSerif-Bold.ttf"),
        2 => include_bytes!("../../../assets/fonts/LiberationMono-Bold.ttf"),
        3 => include_bytes!("../../../assets/fonts/Roboto[wdth,wght].ttf"),
        4 => include_bytes!("../../../assets/fonts/OpenSans[wdth,wght].ttf"),
        5 => include_bytes!("../../../assets/fonts/Lato-Bold.ttf"),
        6 => include_bytes!("../../../assets/fonts/Montserrat[wght].ttf"),
        7 => include_bytes!("../../../assets/fonts/Oswald[wght].ttf"),
        8 => include_bytes!("../../../assets/fonts/Raleway[wght].ttf"),
        9 => include_bytes!("../../../assets/fonts/Poppins-Bold.ttf"),
        10 => include_bytes!("../../../assets/fonts/Nunito[wght].ttf"),
        11 => include_bytes!("../../../assets/fonts/Merriweather[opsz,wdth,wght].ttf"),
        12 => include_bytes!("../../../assets/fonts/SourceSans3[wght].ttf"),
        13 => include_bytes!("../../../assets/fonts/NotoSansRunic-Regular.ttf"),
        _ => include_bytes!("../../../assets/fonts/LiberationSans-Bold.ttf"),
    }
}

/// Decorative Latin-to-Younger-Futhark approximation, not a language translation.
/// The saved label remains unchanged; only rendered text is substituted.
fn decorative_runes(text: &str) -> String {
    let mut out = String::new();
    for c in text.chars() {
        let rune = match c.to_ascii_uppercase() {
            'A' => "ᛅ",
            'B' | 'P' => "ᛒ",
            'C' | 'G' | 'K' | 'Q' => "ᚴ",
            'D' | 'T' => "ᛏ",
            'E' | 'I' | 'J' => "ᛁ",
            'F' | 'V' => "ᚠ",
            'H' => "ᚼ",
            'L' => "ᛚ",
            'M' => "ᛘ",
            'N' => "ᚾ",
            'O' => "ᚬ",
            'R' => "ᚱ",
            'S' | 'Z' => "ᛋ",
            'U' | 'W' => "ᚢ",
            'X' => "ᚴᛋ",
            'Y' => "ᛦ",
            _ => {
                out.push(c);
                continue;
            }
        };
        out.push_str(rune);
    }
    out
}
#[cfg(test)]
mod font_tests {
    use super::*;
    #[test]
    fn histogram_groups_five_ranges_and_keeps_traffic_directions_separate() {
        let samples = [[0, 100], [19, 80], [20, 80], [60, 40], [100, 0]];
        assert_eq!(super::histogram(&samples, 0, 100), [2, 1, 0, 1, 1]);
        assert_eq!(super::histogram(&samples, 1, 100), [1, 0, 1, 0, 3]);
    }

    #[test]
    fn monitor_color_and_bold_change_the_reading_without_wrapping() {
        let color = [255, 70, 70];
        let mut normal = vec![0; 120 * 120 * 3];
        let mut bold = normal.clone();
        for (canvas, weight) in [(&mut normal, false), (&mut bold, true)] {
            draw_monitor(
                canvas,
                ["RAM: 100%".into(), String::new()],
                false,
                false,
                color,
                weight,
            );
        }
        let ink = |canvas: &[u8]| {
            canvas
                .chunks_exact(3)
                .filter(|pixel| **pixel == color)
                .count()
        };
        assert!(ink(&normal) > 0);
        assert!(ink(&bold) > ink(&normal));
        let ink_rows = bold
            .chunks_exact(120 * 3)
            .filter(|row| row.iter().any(|&byte| byte != 0))
            .count();
        assert!(ink_rows < 24, "percentage reading remains on one line");
        let font = FontRef::new(font_bytes(MONITOR_FONT)).unwrap();
        assert!(font.charmap().map('↓').is_some());
        assert!(font.charmap().map('↑').is_some());
        let series = monitor_series_colors(Some(color));
        assert_eq!(series[0], color);
        assert_ne!(series[0], series[1]);
    }

    #[test]
    fn chart_styles_keep_the_title_region_and_render_different_pixels() {
        let captions = ["45%".into(), String::new()];
        let mut line = vec![30; 120 * 120 * 3];
        let mut histogram = line.clone();
        let samples = [[0, 0], [45, 0], [100, 0], [45, 0]];
        super::draw_monitor_chart(
            &mut line,
            captions.clone(),
            MonitorPlot {
                history: &samples,
                distribution: false,
                sample_window: 30,
                ceiling: 100,
            },
            (true, false),
            None,
            false,
        );
        super::draw_monitor_chart(
            &mut histogram,
            captions,
            MonitorPlot {
                history: &samples,
                distribution: true,
                sample_window: 30,
                ceiling: 100,
            },
            (true, false),
            None,
            false,
        );
        assert_ne!(line, histogram);
        assert!(line[..48 * 120 * 3].iter().all(|&byte| byte == 30));
        assert!(histogram[..48 * 120 * 3].iter().all(|&byte| byte == 30));
    }

    #[test]
    fn enlarged_gauge_values_fit_inside_their_rows() {
        for font in 0..14 {
            for (label, rows) in [("Live", 30), ("100%", 23), ("Audio", 27)] {
                let mut pixels = vec![0; 81 * rows * 3];
                draw_canvas(
                    &mut pixels,
                    label,
                    [255; 3],
                    Canvas {
                        left_aligned: false,
                        width: 81,
                        height: rows,
                        anchor: 1,
                        size: 48.,
                        font,
                        weight: 700.0,
                        wrap: true,
                        backing: false,
                    },
                );
                assert!(pixels.iter().any(|v| *v != 0), "font {font}, {label}");
                assert!(pixels[..81 * 3].iter().all(|v| *v == 0));
                assert!(pixels[(rows - 1) * 81 * 3..].iter().all(|v| *v == 0));
            }
        }
    }
    #[test]
    fn every_font_renders_and_runic_retains_numbers() {
        for kind in 0..14 {
            let font = FontRef::new(font_bytes(kind)).unwrap();
            let text = if kind == 13 {
                decorative_runes("ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789")
            } else {
                "Volume 75".into()
            };
            for c in text.chars() {
                assert!(font.charmap().map(c).is_some(), "font {kind}, missing {c}");
            }
            let mut pixels = vec![0; 120 * 120 * 3];
            draw_styled(
                &mut pixels,
                "Volume 75",
                1,
                false,
                false,
                [255, 255, 255],
                Typography {
                    font: kind,
                    scale: 1.,
                },
            );
            assert!(pixels.iter().any(|v| *v != 0), "font {kind}");
        }
    }
    #[test]
    fn runes_are_case_insensitive_and_keep_original_label_untouched() {
        let label = "Viking 42";
        assert_eq!(decorative_runes(label), "ᚠᛁᚴᛁᚾᚴ 42");
        assert_eq!(decorative_runes(label), decorative_runes("VIKING 42"));
        assert_eq!(label, "Viking 42");
    }

    #[test]
    fn emoji_sequences_remain_visible_without_panicking() {
        for label in ["🔊", "👩‍💻", "🎚️ Studio"] {
            let mut emoji = vec![0; 120 * 120 * 3];
            draw(&mut emoji, label, 1, false, false, [255; 3]);
            assert!(
                emoji.iter().any(|v| *v != 0),
                "fallback rendering for {label}"
            );
        }
    }
    #[test]
    fn emoji_symbols_render_as_glyphs_in_every_selected_font() {
        for font in 0..14 {
            for label in ["✅", "🔊", "🎵", "🙂", "🔥"] {
                let typography = Typography { font, scale: 1. };
                let mut actual = vec![0; 120 * 120 * 3];
                let mut replacement = actual.clone();
                draw_styled(&mut actual, label, 1, false, false, [255; 3], typography);
                draw_styled(&mut replacement, "?", 1, false, false, [255; 3], typography);
                assert!(
                    actual.iter().any(|v| *v != 0),
                    "missing {label} in font {font}"
                );
                assert_ne!(
                    actual, replacement,
                    "question mark substituted for {label} in font {font}"
                );
            }
        }
    }
    #[test]
    fn fallback_symbols_obey_caption_color_and_variation_selectors_do_not_add_glyphs() {
        let mut plain = vec![0; 120 * 120 * 3];
        let mut variation = plain.clone();
        draw(&mut plain, "✅", 1, false, false, [255, 0, 0]);
        draw(&mut variation, "✅️", 1, false, false, [255, 0, 0]);
        assert_eq!(plain, variation);
        assert!(plain.chunks_exact(3).any(|p| p[0] > 0));
        assert!(plain.chunks_exact(3).all(|p| p[1] == 0 && p[2] == 0));
        assert!(plain[..120 * 3].iter().all(|v| *v == 0));
        assert!(plain[119 * 120 * 3..].iter().all(|v| *v == 0));
    }
}
