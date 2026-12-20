shader_type canvas_item;

// 主菜单动态背景：
// - 直接让原画中的烟雾云团缓慢起伏、明暗流动（基于画面亮度/低饱和度提取烟雾区域，不叠加"迷雾层"）
// - 几处原画炮口亮点的暖色明灭
// - 少量缓慢上升的火星/灰烬
// - 整屏压暗 + 静态暗角（不做上下/左右分段的遮罩，避免出现竖线）
// 所有动态效果都在背景层完成，标题与按钮绘制在其上方，不受影响。

uniform sampler2D bg_texture : source_color, filter_linear_mipmap, repeat_disable;
uniform vec2 image_size = vec2(2048.0, 1152.0);
uniform float intensity : hint_range(0.0, 2.0) = 1.0;
uniform float dim_amount : hint_range(0.2, 1.0) = 0.62;
uniform float speed : hint_range(0.0, 3.0) = 1.0;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float cannon_flash(vec2 p, vec2 center, float radius, float phase, float rate, float t) {
	vec2 d = (p - center) * vec2(image_size.x / image_size.y, 1.0);
	float glow = exp(-dot(d, d) / max(radius * radius, 0.00001));
	float pulse = 0.12 + 0.88 * pow(0.5 + 0.5 * sin(t * rate + phase), 6.0);
	return glow * pulse;
}

float ember_glow(vec2 p, float aspect, float t) {
	float acc = 0.0;
	for (int i = 0; i < 10; i++) {
		float fi = float(i);
		float h1 = hash21(vec2(fi * 13.17 + 2.1, 5.3));
		float h2 = hash21(vec2(fi * 7.31 + 9.7, 1.9));
		float h3 = hash21(vec2(fi * 4.73 + 3.3, 8.1));
		float base_y = 0.30 + h2 * 0.68;
		float rise = (0.005 + h1 * 0.009) * t;
		float y = fract(base_y - rise);
		float x = (0.05 + h3 * 0.90) * aspect + sin(t * (0.10 + h2 * 0.15) + fi * 2.3) * 0.012;
		vec2 d = (p - vec2(x, y)) * vec2(aspect, 1.0);
		float spark = smoothstep(0.0011 + h1 * 0.0009, 0.0, length(d));
		float flicker = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(t * (2.0 + h3 * 2.5) + fi * 4.1), 2.0);
		float vfade = smoothstep(0.0, 0.06, y) * (1.0 - smoothstep(0.94, 1.0, y));
		acc += spark * flicker * vfade;
	}
	return acc;
}

void fragment() {
	float rect_aspect = SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x;
	float img_aspect = image_size.x / image_size.y;
	vec2 img_uv = UV;
	// cover：保持 16:9 画面，按窗口比例裁切
	if (rect_aspect > img_aspect) {
		img_uv.y = (img_uv.y - 0.5) * (img_aspect / rect_aspect) + 0.5;
	} else {
		img_uv.x = (img_uv.x - 0.5) * (rect_aspect / img_aspect) + 0.5;
	}
	vec2 safe_uv = clamp(img_uv, vec2(0.002), vec2(0.998));
	vec3 base = texture(bg_texture, safe_uv).rgb;

	float aspect = max(rect_aspect, 0.1);
	float t = TIME * speed;

	// 从原画的低分辨率 mip 层提取烟雾区域：偏亮且低饱和度。
	// 用低分辨率可以滤掉细小的白色腰带/高光，只保留大块烟雾云团，烟雾之外保持静帧。
	vec3 low = textureLod(bg_texture, safe_uv, 4.0).rgb;
	float low_luma = dot(low, vec3(0.299, 0.587, 0.114));
	float low_mx = max(low.r, max(low.g, low.b));
	float low_mn = min(low.r, min(low.g, low.b));
	float low_sat = (low_mx - low_mn) / max(low_mx, 0.001);
	float smoke_mask = smoothstep(0.26, 0.56, low_luma) * (1.0 - smoothstep(0.15, 0.40, low_sat));

	// 烟雾云团的缓慢起伏：只在烟雾区域内对原画做小幅、平滑的 UV 扰动
	vec2 np = img_uv * vec2(img_aspect, 1.0);
	float n1 = value_noise(np * 3.0 + vec2(t * 0.035, -t * 0.020));
	float n2 = value_noise(np * 5.5 + vec2(-t * 0.050, t * 0.025) + vec2(4.7, 1.3));
	vec2 warp = (vec2(n1, n2) - 0.5) * vec2(0.008, 0.006) * smoke_mask * intensity;
	vec3 warped = texture(bg_texture, clamp(img_uv + warp, vec2(0.002), vec2(0.998))).rgb;
	vec3 col = mix(base, warped, smoke_mask);

	// 烟雾内部的缓慢明暗流动
	float breathe = value_noise(np * 2.0 + vec2(-t * 0.022, t * 0.014) + vec2(2.3, 6.1));
	col *= 1.0 + smoke_mask * (breathe - 0.5) * 0.22 * intensity;

	// 整屏均匀压暗 + 静态暗角（无竖向/横向渐变条）
	col *= dim_amount;
	vec2 vp = (UV - 0.5) * vec2(aspect, 1.0);
	float vig = smoothstep(0.62, 1.15, length(vp));
	col *= 1.0 - vig * 0.20 * intensity;

	// 原画炮口亮点的暖色明灭
	float flashes = 0.0;
	flashes += cannon_flash(img_uv, vec2(0.244, 0.434), 0.070, 0.0, 0.72, t) * 1.00;
	flashes += cannon_flash(img_uv, vec2(0.492, 0.430), 0.055, 1.7, 0.86, t) * 0.90;
	flashes += cannon_flash(img_uv, vec2(0.880, 0.439), 0.050, 3.1, 0.64, t) * 0.75;
	flashes += cannon_flash(img_uv, vec2(0.398, 0.724), 0.065, 4.2, 0.92, t) * 0.90;
	flashes += cannon_flash(img_uv, vec2(0.750, 0.706), 0.050, 5.3, 0.78, t) * 0.70;
	col += vec3(1.0, 0.50, 0.16) * flashes * 0.45 * intensity;

	// 少量缓慢上升的火星/灰烬
	float embers = ember_glow(vec2(UV.x * aspect, UV.y), aspect, t);
	col += vec3(1.0, 0.55, 0.20) * embers * 0.45 * intensity;

	COLOR = vec4(clamp(col, 0.0, 1.0), 1.0);
}
