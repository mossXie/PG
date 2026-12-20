shader_type canvas_item;
render_mode unshaded;

// 胶片颗粒游戏世界后处理：
// 读取下层世界画面（CanvasLayer 10；不含 HUD/暂停菜单），叠加按 24fps 更新的中性黑白颗粒。
// 只加颗粒、不改色调/对比度；暗部与中间调略强，高光处收敛，避免盖住细节与文字。

uniform sampler2D screen_texture : hint_screen_texture, repeat_disable, filter_linear;
uniform float grain_intensity : hint_range(0.0, 0.30) = 0.085; // 颗粒总强度
uniform float grain_fps : hint_range(1.0, 60.0) = 24.0;        // 颗粒刷新帧率，模拟胶片逐帧
uniform float grain_size : hint_range(0.5, 4.0) = 1.0;         // 颗粒基础像素大小

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float grain_sample(vec2 pixel, float tick) {
	// 三种颗粒尺寸叠加：单像素细粒 + 1.5 倍中粒 + 2.5 倍团块，避免均匀电视雪花感
	float fine = hash12(floor(pixel / grain_size) + vec2(tick * 19.7, tick * 7.3));
	float mid = hash12(floor(pixel / (grain_size * 1.5)) + vec2(tick * 3.1, tick * 23.9));
	float clump = hash12(floor(pixel / (grain_size * 2.5)) + vec2(tick * 11.3, tick * 5.7));
	return (fine - 0.5) * 0.35 + (mid - 0.5) * 0.40 + (clump - 0.5) * 0.25;
}

void fragment() {
	vec3 col = texture(screen_texture, SCREEN_UV).rgb;
	float luma = dot(col, vec3(0.299, 0.587, 0.114));
	float tick = floor(TIME * grain_fps);
	vec2 pixel = floor(SCREEN_UV / SCREEN_PIXEL_SIZE);
	float n = grain_sample(pixel, tick);
	float weight = mix(1.0, 0.45, smoothstep(0.35, 0.90, luma));
	col += n * grain_intensity * weight;
	COLOR = vec4(clamp(col, 0.0, 1.0), 1.0);
}
