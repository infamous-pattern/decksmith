//! Saved GNOME display controls and their read-only feedback subscriptions.
use crate::pages::Action;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Control {
    Brightness,
    BrightnessPreset,
    Warmth,
    Zoom,
    ZoomToggle,
}

pub fn valid_target(target: &str) -> bool {
    target.len() == 64
        && target
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

impl Control {
    pub fn valid(self, target: Option<&str>, amount: i16) -> bool {
        let relative = amount != 0 && (-20..=20).contains(&amount);
        match self {
            Self::Brightness => target.is_some_and(valid_target) && relative,
            Self::BrightnessPreset => {
                target.is_some_and(valid_target) && (1..=100).contains(&amount)
            }
            Self::Warmth | Self::Zoom => target.is_none() && relative,
            Self::ZoomToggle => target.is_none() && amount == 0,
        }
    }

    pub fn status_key(self, target: Option<&str>) -> Option<String> {
        match self {
            Self::Brightness | Self::BrightnessPreset => Some(format!(
                "display:brightness:{}",
                target.filter(|v| valid_target(v))?
            )),
            Self::Warmth => Some("display:warmth".into()),
            Self::Zoom | Self::ZoomToggle => Some("display:zoom".into()),
        }
    }
}

pub fn status_key(action: &Action) -> Option<String> {
    match action {
        Action::Display {
            control, target, ..
        } => control.status_key(target.as_deref()),
        _ => None,
    }
}

pub fn valid_status(key: &str) -> bool {
    matches!(key, "display:warmth" | "display:zoom")
        || key
            .strip_prefix("display:brightness:")
            .is_some_and(valid_target)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pages::{Config, Pages, TouchState};
    use decksmith_core::RawEvent;
    use serde_json::json;

    #[test]
    fn saved_display_controls_resolve_and_preserve_hardware_feedback() {
        let target = "a".repeat(64);
        let mut layout: serde_json::Value =
            serde_json::from_slice(include_bytes!("../../../config/audio.json")).unwrap();
        layout["pages"][0]["keys"][0]["action"] =
            json!({"type":"display","control":"brightness_preset","target":target,"amount":30});
        layout["pages"][0]["keys"][1]["action"] =
            json!({"type":"display","control":"warmth","amount":-2});
        layout["dials"] = json!([
            {"label":"Monitor brightness","rotation":"monitor_brightness","display_target":target,"step":2,"press":{"type":"none"}},
            {"label":"Night Light warmth","rotation":"night_light_warmth","step":1,"press":{"type":"none"}},
            {"label":"Desktop zoom","rotation":"desktop_zoom","step":1,"press":{"type":"display","control":"zoom_toggle","amount":0}},
            {"label":"Idle","rotation":"none","step":1,"press":{"type":"none"}},
        ]);
        let bytes = serde_json::to_vec(&layout).unwrap();
        let controls = Config::parse(&bytes).unwrap().model_controls();
        let brightness = format!("display:brightness:{target}");
        assert!(controls.provider_pages()[0].system.contains(&brightness));
        assert!(controls.provider_pages()[0].system.contains("display:zoom"));
        assert!(matches!(
            controls.resolve(0, &RawEvent::DialRotate { index: 0, ticks: -2 }),
            Some(Action::Display { control: Control::Brightness, target: Some(id), amount: -4 }) if id == target
        ));
        assert!(matches!(
            controls.resolve(
                0,
                &RawEvent::DialPush {
                    index: 2,
                    pressed: false
                }
            ),
            Some(Action::Display {
                control: Control::ZoomToggle,
                amount: 0,
                ..
            })
        ));
        let mut pages = Pages::parse(&bytes).unwrap();
        let before = pages.preview_touch(0, TouchState::default()).unwrap();
        let mut known = TouchState::default();
        known.system.insert(
            brightness.clone(),
            crate::system_actions::State {
                available: true,
                active: true,
                text: "42%".into(),
            },
        );
        let after = pages.preview_touch(0, known.clone()).unwrap();
        known.system.get_mut(&brightness).unwrap().text = "75%".into();
        let updated = pages.preview_touch(0, known).unwrap();
        assert_ne!(before, after);
        assert_ne!(after, updated);
        layout["dials"][0]["display_target"] = json!("DP-3");
        assert!(Config::parse(&serde_json::to_vec(&layout).unwrap()).is_err());
    }
}
