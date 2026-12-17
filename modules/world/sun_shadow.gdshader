shader_type canvas_item;
render_mode unshaded;

// 太阳有限软阴影：对每个屏幕像素沿“指向光源”方向做 SDF 步进，
// 用行进过程中到表面的相对间隙计算软阴影因子，边缘柔和、长度有限。

uniform vec4 shadow_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform vec2 light_dir = vec2(-1.0, 0.0);   // 指向光源的单位向量
uniform float shadow_length = 200.0;        // 阴影最大长度（像素，GDScript 随太阳高度更新）
uniform float strength = 1.0;               // 整体强度（随太阳能量，夜晚为 0）
uniform float penumbra = 6.0;               // 软阴影系数，越小边缘越柔和

const float HIT_THRESHOLD = 0.05;
const int MAX_STEPS = 48;

void fragment() {
	vec2 at = screen_uv_to_sdf(SCREEN_UV);
	float alpha = 0.0;
	// 仅在遮挡物外部（SDF>0）的地面上计算投影，物体本身不画阴影
	if (texture_sdf(at) > 0.0) {
		float accum = 0.0;
		float soft = 1.0;
		for (int i = 0; i < MAX_STEPS; i++) {
			float d = texture_sdf(at);
			if (d < HIT_THRESHOLD) {
				soft = 0.0;  // 完全命中：本影区填实
				break;
			}
			// 软阴影因子：当前间隙 d 相对行进距离的比值
			soft = min(soft, d * penumbra / max(accum, 1.0));
			at += d * light_dir;
			accum += d;
			if (accum >= shadow_length) {
				break;
			}
		}
		alpha = 1.0 - clamp(soft, 0.0, 1.0);
	}
	COLOR = vec4(shadow_color.rgb, alpha * strength * shadow_color.a);
}
