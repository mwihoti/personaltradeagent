FROM python:3.13-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    groq ccxt pandas ta colorama python-dotenv requests python-binance

COPY agent.py config.py data.py executor.py main.py risk.py telegram_bot.py ./

CMD ["python", "-u", "main.py"]
