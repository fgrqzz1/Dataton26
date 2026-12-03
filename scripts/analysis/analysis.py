import os
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Настройка подключения
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Не найден DATABASE_URL в .env")

engine = create_engine(DATABASE_URL)

print("Начинаем анализ активности пользователей...")

# Выгрузка данных
query_users = """
    WITH user_stats AS (
        SELECT 
            uid,
            COUNT(*) FILTER (WHERE event_type = 'listen') AS total_listens,
            AVG(played_ratio_pct) FILTER (WHERE event_type = 'listen') AS avg_played_ratio,
            COUNT(*) FILTER (WHERE event_type = 'listen' AND is_organic = TRUE)::FLOAT / 
                NULLIF(COUNT(*) FILTER (WHERE event_type = 'listen'), 0) AS organic_share,
            COUNT(*) FILTER (WHERE event_type = 'like') AS likes,
            COUNT(*) FILTER (WHERE event_type = 'dislike') AS dislikes
        FROM core.events
        GROUP BY uid
        HAVING COUNT(*) FILTER (WHERE event_type = 'listen') > 0
    )
    SELECT 
        *,
        -- Считаем реакции на 100 прослушиваний
        (likes::FLOAT / total_listens) * 100 AS likes_per_100,
        (dislikes::FLOAT / total_listens) * 100 AS dislikes_per_100
    FROM user_stats
"""
print("Загрузка статистики по пользователям...")
df_users = pd.read_sql(query_users, engine)
print(f"Всего активных пользователей: {len(df_users):,}")

# 1. Смотрим распределение прослушиваний
print("\n" + "="*50)
print("1. РАСПРЕДЕЛЕНИЕ ПРОСЛУШИВАНИЙ")
print("="*50)

# Сортируем пользователей по убыванию прослушиваний
df_users = df_users.sort_values(by='total_listens', ascending=False).reset_index(drop=True)
total_listens_all = df_users['total_listens'].sum()

# Считаем накопительную долю прослушиваний
df_users['cumulative_share'] = df_users['total_listens'].cumsum() / total_listens_all * 100

def get_top_share(pct):
    n_users = int(len(df_users) * (pct / 100))
    if n_users == 0: return 0
    return df_users.iloc[n_users - 1]['cumulative_share']

for pct in [1, 5, 10, 20]:
    share = get_top_share(pct)
    print(f"Топ-{pct}% пользователей - {share:.2f}% всех прослушиваний.")

# Строим график концентрации прослушиваний
plt.figure(figsize=(8, 6))
x_axis = np.arange(1, len(df_users) + 1) / len(df_users) * 100
plt.plot(x_axis, df_users['cumulative_share'], color='purple', linewidth=2)
plt.plot([0, 100], [0, 100], linestyle='--', color='gray', label='Идеальное равенство')
plt.title('Концентрация прослушиваний')
plt.xlabel('Доля пользователей (отсортировано по активности), %')
plt.ylabel('Накопительная доля прослушиваний, %')
plt.fill_between(x_axis, df_users['cumulative_share'], x_axis, color='purple', alpha=0.1)
plt.legend()
plt.grid(True, linestyle='--', alpha=0.7)
plt.savefig(ROOT / "graphics/listening_concentration.png", dpi=300, bbox_inches='tight')
plt.show()

# 2. Сравниваем ТОП-10% с остальными 90%
print("\n" + "="*50)
print("2. СРАВНЕНИЕ ТОП-10% И ОСТАЛЬНЫХ 90%")
print("ОБЩИЕ РЕЗУЛЬТАТЫ")
print("="*50)

n_top = int(len(df_users) * 0.10)
df_top = df_users.iloc[:n_top]
df_rest = df_users.iloc[n_top:]

# Собираем средние показатели для двух групп
metrics = {
    'Средний % прослушивания (played_ratio)': ('avg_played_ratio', '%.2f%%'),
    'Доля органических прослушиваний (is_organic)': ('organic_share', '%.2%'),
    'Лайков на 100 прослушиваний': ('likes_per_100', '%.2f'),
    'Дизлайков на 100 прослушиваний': ('dislikes_per_100', '%.2f')
}

for name, (col, fmt) in metrics.items():
    top_val = df_top[col].mean()
    rest_val = df_rest[col].mean()
    
    # Форматируем проценты, если нужно
    if '%' in name:
        print(f"{name}:")
        print(f"  Топ-10%: {top_val*100 if col == 'organic_share' else top_val:.2f}% | Остальные: {rest_val*100 if col == 'organic_share' else rest_val:.2f}%")
        
        # Проверяем статистическую значимость
        stat, p_val = stats.mannwhitneyu(df_top[col].dropna(), df_rest[col].dropna(), alternative='two-sided')
        print(f"  p-value: {p_val:.2e} ({'Значимо' if p_val < 0.05 else 'Не значимо'})\n")
    else:
        print(f"{name}:")
        print(f"  Топ-10%: {top_val:.2f} | Остальные: {rest_val:.2f}")
        
        stat, p_val = stats.mannwhitneyu(df_top[col].dropna(), df_rest[col].dropna(), alternative='two-sided')
        print(f"  p-value: {p_val:.2e} ({'Значимо' if p_val < 0.05 else 'Не значимо'})\n")

# Визуализация различий
print("\nСтроим графики различий...")

df_bars = pd.DataFrame({
    'group': ['Top 10%', 'Bottom 90%'],
    'avg_played': [df_top['avg_played_ratio'].mean(), df_rest['avg_played_ratio'].mean()],
    'organic_share': [df_top['organic_share'].mean() * 100, df_rest['organic_share'].mean() * 100],
    'likes': [df_top['likes_per_100'].mean(), df_rest['likes_per_100'].mean()],
    'dislikes': [df_top['dislikes_per_100'].mean(), df_rest['dislikes_per_100'].mean()]
})

fig, axes = plt.subplots(1, 4, figsize=(16, 5))

def add_labels(ax, fmt):
    for container in ax.containers:
        ax.bar_label(container, fmt=fmt, padding=3, fontweight='bold')

# Процент прослушивания
ax1 = sns.barplot(data=df_bars, x='group', y='avg_played', hue='group', palette=['#FF7F0E', '#1F77B4'], legend=False, ax=axes[0])
ax1.set_title('Средний % прослушивания')
ax1.set_ylabel('%')
ax1.set_ylim(0, 100)
add_labels(ax1, '%.1f')

# Доля органических прослушиваний
ax2 = sns.barplot(data=df_bars, x='group', y='organic_share', hue='group', palette=['#FF7F0E', '#1F77B4'], legend=False, ax=axes[1])
ax2.set_title('Доля органических прослушиваний')
ax2.set_ylabel('%')
ax2.set_ylim(0, 100)
add_labels(ax2, '%.1f')

# Лайки на 100 прослушиваний
ax3 = sns.barplot(data=df_bars, x='group', y='likes', hue='group', palette=['#FF7F0E', '#1F77B4'], legend=False, ax=axes[2])
ax3.set_title('Лайков на 100 прослушиваний')
ax3.set_ylabel('Количество лайков')
ax3.set_ylim(0, df_bars['likes'].max() * 1.2) 
add_labels(ax3, '%.2f')

# Дизлайки на 100 прослушиваний
ax4 = sns.barplot(data=df_bars, x='group', y='dislikes', hue='group', palette=['#FF7F0E', '#1F77B4'], legend=False, ax=axes[3])
ax4.set_title('Дизлайков на 100 прослушиваний')
ax4.set_ylabel('Количество дизлайков')
ax4.set_ylim(0, df_bars['dislikes'].max() * 1.2)
add_labels(ax4, '%.2f')

plt.tight_layout()
plt.savefig(ROOT / "graphics/top_vs_rest_metrics.png", dpi=300, bbox_inches='tight')
plt.show()
print("График сохранен в папку 'graphics/'")

# 3. Устойчивость концентрации по месяцам
print("\n" + "="*50)
print("3. УСТОЙЧИВОСТЬ КОНЦЕНТРАЦИИ ПО МЕСЯЦАМ")
print("="*50)

query_months = """
    WITH monthly_listens AS (
        SELECT 
            uid,
            FLOOR((timestamp / 17280.0) / 30)::INT AS month_num,
            COUNT(*) AS listens
        FROM core.events
        WHERE event_type = 'listen'
        GROUP BY uid, month_num
    ),
    ranked_users AS (
        SELECT 
            month_num,
            uid,
            listens,
            ROW_NUMBER() OVER(PARTITION BY month_num ORDER BY listens DESC) as rn,
            SUM(listens) OVER(PARTITION BY month_num) as total_month_listens,
            COUNT(uid) OVER(PARTITION BY month_num) as total_month_users
        FROM monthly_listens
    )
    SELECT 
        month_num,
        SUM(listens) AS total_listens,
        COUNT(uid) AS active_users,
        (SUM(listens) FILTER (WHERE rn <= (total_month_users * 0.10))::FLOAT / SUM(listens)) * 100 AS top10_share
    FROM ranked_users
    GROUP BY month_num
    ORDER BY month_num;
"""

print("Расчет концентрации по месяцам...")
try:
    df_months = pd.read_sql(query_months, engine)
    df_months['Месяц'] = df_months['month_num'] + 1
    
    print("\nДоля прослушиваний топ-10% по месяцам:")
    print(df_months[['Месяц', 'active_users', 'top10_share']].to_string(index=False))
    
    # Строим график устойчивости
    plt.figure(figsize=(10, 5))
    sns.lineplot(
        data=df_months, 
        x='Месяц', 
        y='top10_share', 
        marker='o', 
        color='green',
        linewidth=2
    )
    
    mean_share = df_months['top10_share'].mean()
    plt.axhline(mean_share, color='red', linestyle='--', label=f'Среднее: {mean_share:.1f}%')
    
    plt.title('Устойчивость концентрации: Доля прослушиваний топ-10% по месяцам')
    plt.xlabel('Месяц от начала датасета')
    plt.ylabel('Доля прослушиваний топ-10% (%)')
    plt.xticks(df_months['Месяц']) 
    plt.ylim(0, 100)
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.7)
    
    plt.savefig(ROOT / "graphics/monthly_concentration.png", dpi=300, bbox_inches='tight')
    plt.show()

    # Вывод текстового ответа на вопрос
    mean_share = df_months['top10_share'].mean()
    std_dev = df_months['top10_share'].std()
    
    # Считаем коэффициент вариации
    cv = (std_dev / mean_share) * 100

    print("\nВЫВОД:")
    print(f"Средняя доля топ-10% за все месяцы: {mean_share:.2f}%")
    print(f"Стандартное отклонение: {std_dev:.2f} п.п.")
    print(f"Коэффициент вариации: {cv:.2f}%")
    
    if cv < 33.3:
        print("Концентрация УСТОЙЧИВА (CV < 33.3%).")
        print("Разброс значений по месяцам незначителен, система стабильна.")
    else:
        print("Концентрация НЕУСТОЙЧИВА (CV >= 33.3%).")
        print("Данные сильно различаются от месяца к месяцу.")

except Exception as e:
    print(f"Ошибка при расчете по месяцам: {e}")
