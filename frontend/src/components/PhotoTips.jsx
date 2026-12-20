import { Maximize, Ruler, ScanEye, SunMedium } from "lucide-react";

const TIPS = [
  { icon: Maximize, title: "Крупний план", text: "Тарілка має займати більшу частину кадру. На дальніх фото рельєф «сплющується», і вага занижується." },
  { icon: ScanEye, title: "Тарілку видно цілком", text: "Борт тарілки — це наша лінійка. Знімайте зверху або під кутом до ~45°." },
  { icon: Ruler, title: "Вкажіть діаметр", text: "Діаметр тарілки втричі зменшує похибку. Його можна зберегти в профілі один раз." },
  { icon: SunMedium, title: "Рівне світло", text: "Без різких тіней і відблисків. Денне світло найкраще." },
];

export default function PhotoTips({ compact = false, row = false }) {
  return (
    <div className={compact ? "space-y-3" : ""}>
      {!compact && (
        <div className="text-center max-w-2xl mx-auto mb-8">
          <p className="text-sm font-semibold text-main-color">Як фотографувати</p>
          <h2 className="mt-2 text-3xl font-bold">4 правила точного результату</h2>
        </div>
      )}
      <div className={compact ? (row ? "grid grid-cols-2 lg:grid-cols-4 gap-2" : "grid grid-cols-2 gap-2") : "grid sm:grid-cols-2 lg:grid-cols-4 gap-4"}>
        {TIPS.map(({ icon: Icon, title, text }) => (
          <div key={title} className={compact ? "rounded-xl bg-light-pink/50 p-3" : "card p-5"}>
            <div className="flex items-center gap-2">
              <Icon className={`${compact ? "w-4 h-4" : "w-5 h-5"} text-main-color shrink-0`} />
              <span className={`font-semibold text-gray-900 ${compact ? "text-xs" : ""}`}>{title}</span>
            </div>
            <p className={`text-gray-600 mt-1 ${compact ? "text-[11px] leading-snug" : "text-sm"}`}>{text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
