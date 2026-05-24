// API base URL — backend
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const WS_BASE  = process.env.NEXT_PUBLIC_WS_URL  || "ws://localhost:8000";

export const MOTION_OPTIONS = [
  { value: "zoom_in",          label: "Yakınlaş (Zoom In)" },
  { value: "zoom_out",         label: "Uzaklaş (Zoom Out)" },
  { value: "pan_left",         label: "Sola Kay" },
  { value: "pan_right",        label: "Sağa Kay" },
  { value: "pan_up",           label: "Yukarı Kay" },
  { value: "pan_down",         label: "Aşağı Kay" },
  { value: "parallax",         label: "2.5D Parallax" },
  { value: "cinematic_zoom_in",label: "Sinematik Zoom" },
  { value: "ken_burns_tl_br",  label: "Ken Burns →↘" },
  { value: "ken_burns_br_tl",  label: "Ken Burns ←↖" },
];

export const TRANSITION_OPTIONS = [
  { value: "fade",       label: "Fade (Siyaha Geçiş)" },
  { value: "crossfade",  label: "Crossfade" },
  { value: "swipe_left", label: "Sola Kaydır" },
  { value: "swipe_right",label: "Sağa Kaydır" },
  { value: "iris_out",   label: "Iris Out (Daire)" },
  { value: "zoom_blur",  label: "Zoom Blur" },
  { value: "cut",        label: "Sert Kesim" },
];
