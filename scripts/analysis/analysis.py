import os
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.api as sm
from statsmodels.formula.api import ols
from scipy import stats
from sqlalchemy import create_engine
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Не найден DATABASE_URL в .env")

engine = create_engine(DATABASE_URL)

# Выгрузка данных
print("Загрузка данных из PostgreSQL...")
query = """
    SELECT 
        is_organic,
        played_ratio_pct,
        track_length_seconds
    FROM core.events
    WHERE event_type = 'listen'
      AND played_ratio_pct IS NOT NULL
      AND track_length_seconds IS NOT NULL
"""
df = pd.read_sql(query, engine)

print(f"Успешно загружено строк: {len(df):,}")

# Проверка на случай, если выборка пустая
if len(df) == 0:
    raise ValueError("Выборка пуста. Проверь, есть ли данные в таблице core.events")

# Переименовываем для красоты графиков
df['source'] = df['is_organic'].map({True: 'Organic', False: 'Recommended'})

# Разбиваем на категории по длине (короткие <2 мин, средние 2-4 мин, длинные >4 мин)
df['track_category'] = pd.cut(
    df['track_length_seconds'], 
    bins=[0, 120, 240, np.inf], 
    labels=['Short (<2 min)', 'Medium (2-4 min)', 'Long (>4 min)']
)

# Убираем возможные NaN в категориях
df = df.dropna(subset=['track_category'])

print("\nРаспределение по категориям:")
print(df.groupby(['track_category', 'source'], observed=True)['played_ratio_pct'].agg(['count', 'mean']))

# Строим графики
print("\nСтроим графики...")
plt.figure(figsize=(10, 6))
sns.pointplot(
    data=df, 
    x='track_category', 
    y='played_ratio_pct', 
    hue='source',
    errorbar='se',
    dodge=0.1,
    markers=['o', 's']
)
plt.title('Средняя доля прослушивания: Рекомендации vs Самостоятельный выбор')
plt.ylabel('Средний played_ratio_pct (%)')
plt.xlabel('Длина трека')
plt.legend(title='Источник')
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Сохраняем график в файл
plt.savefig(ROOT / "graphics/graphic.png", dpi=300, bbox_inches='tight')
plt.show()

# Статистический анализ
print("\n" + "="*50)
print("ОБЩИЕ РЕЗУЛЬТАТЫ")
print("="*50)
# Формула: played_ratio ~ длина + источник + их взаимодействие
model = ols('played_ratio_pct ~ C(track_category) + C(source) + C(track_category):C(source)', data=df).fit()
anova_table = sm.stats.anova_lm(model, typ=2)
print(anova_table)

# Интерпретация результатов
p_value_interaction = anova_table.loc['C(track_category):C(source)', 'PR(>F)']
print("\nИНТЕРПРЕТАЦИЯ:")
if p_value_interaction < 0.05:
    print(f"✅ Гипотеза ПРИНИМАЕТСЯ (p-value = {p_value_interaction:.2e}).")
    print("Различия между рекомендациями и органикой ЗАВИСЯТ от длины трека.")
else:
    print(f"❌ Гипотеза ОТВЕРГАЕТСЯ (p-value = {p_value_interaction:.2f}).")
    print("Эффект от источника одинаков для всех длин треков.")

# Попарное сравнение
print("\n" + "="*50)
print("ПОПАРНОЕ СРАВНЕНИЕ")
print("="*50)

for cat in df['track_category'].cat.categories:
    subset = df[df['track_category'] == cat]
    
    organic = subset[subset['source'] == 'Organic']['played_ratio_pct']
    recommended = subset[subset['source'] == 'Recommended']['played_ratio_pct']
    
    if len(organic) > 0 and len(recommended) > 0:
        stat, p_val = stats.mannwhitneyu(organic, recommended, alternative='two-sided')
        
        print(f"\n--- {cat} ---")
        print(f"  Органика:     {organic.mean():.2f}% (медиана: {organic.median():.0f}%)")
        print(f"  Рекомендации: {recommended.mean():.2f}% (медиана: {recommended.median():.0f}%)")
        print(f"  Разница:      {organic.mean() - recommended.mean():.2f} п.п.")
        print(f"  p-value:      {p_val:.2e}")
        
        if p_val < 0.05:
            print("  -> Различия статистически значимы.")
        else:
            print("  -> Различия НЕ значимы.")