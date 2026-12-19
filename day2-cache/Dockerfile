FROM python:3.11-slim
WORKDIR /app

# 黄金顺序：先单独拷贝依赖清单并安装（国内走清华源飞快）
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

# 最后再拷贝经常改动的业务代码！
COPY app.py .
CMD ["python", "app.py"]
