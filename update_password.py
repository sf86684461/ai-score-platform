#!/usr/bin/env python3
import sqlite3
from werkzeug.security import generate_password_hash

# 连接到数据库
conn = sqlite3.connect('instance/ai_score.db')
cursor = conn.cursor()

# 生成密码哈希
password = 'wangyongxiu123'
hash_value = generate_password_hash(password)

print(f"生成的密码哈希: {hash_value}")
print(f"哈希长度: {len(hash_value)}")

# 更新数据库
cursor.execute("UPDATE users SET password_hash = ? WHERE username = ?", (hash_value, 'wangyongxiu'))
conn.commit()

# 验证更新
cursor.execute("SELECT username, password_hash, LENGTH(password_hash) FROM users WHERE username = ?", ('wangyongxiu',))
result = cursor.fetchone()
print(f"更新结果: {result}")

conn.close()
print("密码更新完成！")