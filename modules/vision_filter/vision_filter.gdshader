shader_type canvas_item;
render_mode unshaded;

// 视野后处理（Darkwood 风格）：
// 锥内：完整画面彩色原画（含动态实体）。
// 锥外：仅静态地形的黑白轮廓（光源也去色），动态实体不出现；保留细微明暗细节。
// 几何锥 + SDF 遮挡共同决定可见系数 vis；边缘大范围羽化，避免硬分界线。

uniform sampler2D screen_tex : hint_screen_texture;
uniform sampler2D env_tex;          // 静态地形纹理（仅 bit1，无动态实体）
uniform sampler2D fog_tex;          // 无缝雾噪声（灰度、平滑）

uniform vec2 viewport_size;        // 逻辑视口尺寸（像素）
uniform vec2 player_screen_pos;     // 玩家屏幕位置（逻辑像素）
uniform float facing;              // 朝向（弧度）
uniform float half_fov;            // 视野半角（弧度）
uniform float clear_radius;        // 清晰彩色半径（像素）
uniform float transition_width;    // 径向过渡带宽度（像素）
uniform float blur_amount;         // 柔化采样偏移（像素）
uniform float cone_softness = 0.75; // 视锥边缘角度羽化宽度（弧度）
uniform float outside_darken_night = 0.02; // 夜间锥外地形压暗系数（近乎不可见）
uniform float outside_darken_day = 0.20;   // 白天锥外地形压暗系数
uniform float vignette_strength = 0.35; // 屏幕边缘暗角强度
uniform float camera_zoom = 1.0;    // 相机缩放（用于把屏幕像素换算回世界像素）
uniform vec2 camera_world_pos;      // 相机世界位置（用于雾层视差）
uniform float near_inner = 0.0;     // 贴身黑白视野内圈（世界像素）
uniform float near_outer = 100.0;   // 贴身黑白视野外圈（世界像素）
uniform float near_brightness_night = 0.38; // 贴身黑白视野夜间亮度
uniform float near_brightness_day = 0.35;   // 贴身黑白视野白天亮度
uniform float fog_scale_high = 1000.0; // 高层雾世界尺度
uniform float fog_scale_low = 560.0;  // 低层雾世界尺度
uniform float fog_parallax_high = 0.62; // 高层雾视差系数（越小越高、越慢）
uniform float fog_parallax_low = 0.86;  // 低层雾视差系数
uniform float fog_drift_speed = 0.03;  // 雾流动速度
uniform float fog_strength_night = 0.26; // 夜间浓雾亮度
uniform float fog_strength_day = 0.03;  // 白天雾亮度（很淡）
uniform int light_count = 0;             // 场内非玩家点光源数量
uniform vec2 light_positions[16];        // 光源相对玩家位置（世界像素）
uniform float light_radii[16];           // 光源影响半径（世界像素）
uniform vec3 light_colors[16];           // 光源暖色
uniform float player_light = 0.0;        // 玩家随身光源是否点亮
uniform vec3 player_light_tint = vec3(1.0, 0.84, 0.56); // 玩家随身的暖光色
uniform float day_factor;          // 日光系数 0（深夜）—1（白昼）

// 无光源处的环境底亮（保证地形轮廓可见，非纯黑）
const float AMBIENT_FLOOR_NIGHT = 0.012;
const float AMBIENT_FLOOR_DAY = 0.065;
const int OCCLUSION_STEPS = 24;
const float OCC_HIT = 0.03;
const int BLUR_SAMPLES = 8;

float grayscale(vec3 c) {
	return dot(c, vec3(0.299, 0.587, 0.114));
}

// 从玩家到目标像素做 SDF 步进，命中遮挡物返回 0，否则返回 1
float occlusion(vec2 start_sdf, vec2 target_sdf) {
	vec2 diff = target_sdf - start_sdf;
	float total = length(diff);
	if (total < 1.0) {
		return 1.0;
	}
	vec2 dir = diff / total;
	float t = 8.0;  // 小偏移，避免贴身误判
	for (int i = 0; i < OCCLUSION_STEPS; i++) {
		vec2 p = start_sdf + dir * t;
		float d = texture_sdf(p);
		if (d < OCC_HIT) {
			return 0.0;
		}
		t += d;
		if (t >= total) {
			return 1.0;
		}
	}
	return 1.0;
}

// 对静态地形纹理做轻微柔化：中心采样加重权重，保留细节、避免过度糊化
vec3 blurred_env(vec2 screen_uv, vec2 pixel_size) {
	vec3 sum = texture(env_tex, screen_uv).rgb * float(BLUR_SAMPLES);
	for (int i = 0; i < BLUR_SAMPLES; i++) {
		float a = float(i) * TAU / float(BLUR_SAMPLES);
		vec2 off = vec2(cos(a), sin(a)) * blur_amount * pixel_size;
		sum += texture(env_tex, screen_uv + off).rgb;
	}
	return sum / float(BLUR_SAMPLES * 2);
}

void fragment() {
	vec2 pixel_size = 1.0 / viewport_size;
	vec2 pixel = SCREEN_UV * viewport_size;
	vec2 to_screen = pixel - player_screen_pos;
	// 换算回世界像素，保证视锥大小不受鼠标滚轮缩放影响
	vec2 to_world = to_screen / max(camera_zoom, 0.001);
	float dist = length(to_world);
	vec3 original = texture(screen_tex, SCREEN_UV).rgb;
	vec3 col = original;
	if (dist >= 12.0) {
		float ang = atan(to_world.y, to_world.x);
		float ang_diff = abs(atan(sin(ang - facing), cos(ang - facing)));
		// 大范围羽化的几何视锥
		float angle_vis = 1.0 - smoothstep(half_fov * 0.55, half_fov + cone_softness, ang_diff);
		// 径向：清晰半径内保持，向外宽范围淡出
		float dist_vis = 1.0 - smoothstep(clear_radius * 0.80, clear_radius + transition_width, dist);
		vec2 player_uv = player_screen_pos * pixel_size;
		float occ = occlusion(screen_uv_to_sdf(player_uv), screen_uv_to_sdf(SCREEN_UV));
		float vis = angle_vis * dist_vis * occ;
		// 锥外：仅静态地形，全部转为黑白，只保留亮度与细节
		vec3 env_col = blurred_env(SCREEN_UV, pixel_size);
		float env_luma = grayscale(env_col);
		float darken = mix(outside_darken_night, outside_darken_day, day_factor);
		float dark_luma = env_luma * darken;
		float luma = dark_luma;
		// 环境底亮随昼夜变化：夜晚视锥外近乎全黑
		float ambient_floor = mix(AMBIENT_FLOOR_NIGHT, AMBIENT_FLOOR_DAY, day_factor);
		luma = max(luma, ambient_floor);
		vec2 screen_world = (SCREEN_UV - vec2(0.5)) * viewport_size / max(camera_zoom, 0.001);
		vec2 world_pos = camera_world_pos + screen_world;
		// 主角身边小范围黑白视野：用原画面的灰度替代纯黑，范围有限、360° 可见
		// 边界用世界空间噪声打破成不规则形状，避免看起来像相机上的圆形光斑
		float near_noise = texture(fog_tex, fract(world_pos / 600.0 + vec2(0.13, 0.71))).r;
		float near_edge = near_outer * (0.75 + 0.5 * near_noise);
		float near_vis = (1.0 - smoothstep(near_inner, near_edge, dist)) * occ;
		float near_luma = grayscale(original) * mix(near_brightness_night, near_brightness_day, day_factor);
		luma = max(luma, near_luma * near_vis);
		// 非玩家身上的点光源：照亮各自范围内的场景，并恢复为黑白可见（不含玩家随身光）
		float light_vis = 0.0;
		vec3 light_tint = vec3(0.0);
		float light_wsum = 0.0;
		for (int i = 0; i < 16; i++) {
			if (i >= light_count) {
				break;
			}
			vec2 lp = to_world - light_positions[i];
			float ld = length(lp);
			float lr = light_radii[i];
			// 用小幅正弦谐波让光照边缘自然不规则，避免夸张的“果冻形”
			float ang = atan(lp.y, lp.x);
			float wobble = 1.0
				+ 0.040 * sin(ang * 3.0 + TIME * 1.6 + float(i))
				+ 0.025 * sin(ang * 5.0 - TIME * 2.4 + float(i) * 2.0);
			float eff_r = lr * wobble;
			float lv = 1.0 - smoothstep(eff_r * 0.55, eff_r, ld);
			float flicker = 0.92
				+ 0.08 * sin(TIME * 4.8 + float(i) * 1.3)
				+ 0.04 * sin(TIME * 9.7 + float(i) * 2.1);
			lv *= clamp(flicker, 0.0, 1.0);
			light_vis = max(light_vis, lv);
			light_tint += light_colors[i] * lv;
			light_wsum += lv;
		}
		light_vis *= occ * clamp(1.0 - day_factor, 0.0, 1.0);
		if (light_wsum > 0.001) {
			light_tint /= light_wsum;
		} else {
			light_tint = vec3(1.0, 0.80, 0.48);
		}
		// 暖光颜色也随时间轻微变化：偏黄 ↔ 偏橙
		float warm_wave = 0.5 + 0.5 * sin(TIME * 4.1);
		light_tint *= mix(vec3(1.0, 0.96, 0.88), vec3(1.0, 0.86, 0.64), warm_wave);
		// 视锥外的光源范围恢复为黑白可见（不染色）。
		// 这里取静态地形捕获 env_col（不含动态实体/火焰粒子）：光源照亮的地面
		// 与墙面会恢复为黑白轮廓，但火焰、烟、火星等动态实体仍按规则隐藏在锥外，
		// 避免火焰在黑白区变成一坨突兀的纯白亮斑。
		float lit_luma = grayscale(env_col) * 0.82;
		luma = max(luma, lit_luma * light_vis);
		// 夜晚浓雾：均匀厚雾底 + 两层反向流动 + 扭曲，形成有纵深的流动雾幕
		vec2 warp_uv = (camera_world_pos * fog_parallax_high + screen_world) / (fog_scale_high * 0.7)
			+ vec2(TIME * fog_drift_speed * 0.8, -TIME * fog_drift_speed * 0.5);
		vec2 warp = vec2(
			texture(fog_tex, fract(warp_uv)).r - 0.5,
			texture(fog_tex, fract(warp_uv * 1.9 + vec2(0.37, 0.21))).r - 0.5
		);
		vec2 fog_uv_high = (camera_world_pos * fog_parallax_high + screen_world) / fog_scale_high
			+ vec2(TIME * fog_drift_speed, TIME * fog_drift_speed * 0.35) + warp * 0.05;
		vec2 fog_uv_low = (camera_world_pos * fog_parallax_low + screen_world) / fog_scale_low
			+ vec2(-TIME * fog_drift_speed * 0.7, TIME * fog_drift_speed * 0.55) - warp * 0.035;
		float fog_high = texture(fog_tex, fract(fog_uv_high)).r;
		float fog_low = texture(fog_tex, fract(fog_uv_low)).r;
		float fog_swirl = fog_high * 0.55 + fog_low * 0.45;
		float fog_density = clamp(0.70 + (fog_swirl - 0.5) * 0.35, 0.0, 1.0);
		float fog_strength = mix(fog_strength_night, fog_strength_day, day_factor);
		// 雾只加厚远处/屏幕边缘，主角附近保持清晰，避免像贴在脸上
		vec2 edge_uv = (SCREEN_UV - vec2(0.5)) * vec2(viewport_size.x / viewport_size.y, 1.0);
		float fog_edge = smoothstep(0.18, 0.66, length(edge_uv));
		float fog_add = fog_density * fog_strength * fog_edge;
		vec3 outside_col = vec3(luma);
		outside_col += vec3(fog_add);
		// 直接用 vis 作为混合系数，锥边过渡更柔和、消除突兀分界线
		col = mix(outside_col, original, vis);
		// 夜间：仅在视锥角度内的外部光源范围恢复彩色可见（不受清晰半径限制）。
		// 视锥外仍只保留黑白轮廓，避免全屏被所有火把照亮。
		float lit_cone_color = clamp(light_vis * angle_vis, 0.0, 1.0);
		col = mix(col, original, lit_cone_color * (1.0 - vis));
		// 视锥内的暖光：火把/油灯范围内给画面叠加暖黄色并随时间轻微变化
		float inner_torch = light_vis * smoothstep(0.15, 0.75, max(vis, angle_vis));
		vec3 warm_tint = light_tint;
		col = mix(col, col * vec3(1.18, 0.99, 0.72), inner_torch * 0.70);
		col += warm_tint * (0.08 * inner_torch);
		// 玩家自身携带的暖光：在视锥内、主角周围形成明显的暖黄光晕
		float pl = player_light * clamp(1.0 - day_factor, 0.0, 1.0);
		float pl_vis = (1.0 - smoothstep(40.0, 280.0, dist)) * pl;
		float inner_player = pl_vis * smoothstep(0.10, 0.70, vis);
		vec3 pl_tint = player_light_tint * mix(vec3(1.0, 0.96, 0.88), vec3(1.0, 0.86, 0.64), warm_wave);
		col = mix(col, col * vec3(1.14, 0.99, 0.76), inner_player * 0.65);
		col += pl_tint * (0.07 * inner_player);
	}
	// 轻微屏幕边缘暗角，接近 Darkwood 的压迫感（不压成纯黑）
	float aspect = viewport_size.x / viewport_size.y;
	vec2 vig_uv = (SCREEN_UV - vec2(0.5)) * vec2(aspect, 1.0);
	float vig = 1.0 - vignette_strength * smoothstep(0.34, 0.86, length(vig_uv));
	col *= vig;
	COLOR = vec4(col, 1.0);
}
