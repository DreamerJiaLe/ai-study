print("1. 成功在防弹沙箱里运行代码！")

try:
    with open("/sandbox/task.py", "a") as f:
        f.write("# 试图篡改原题")
    print("糟糕，原文件被改掉了！")
except OSError as e:
    print(f"2. 安全拦截成功（防篡改生效）: {e}")

try:
    with open("/tmp/draft.txt", "w") as f:
        f.write("hello tmp")
    print("3. 临时内存草稿区 /tmp 写入成功！")
except OSError as e:
    print(f"写入 /tmp 失败: {e}")
