# Сервис-обёртка над моделью с использованием MLServer (sklearn, .pkl)

Модель: `model.pkl` из HuggingFace: https://huggingface.co/scikit-learn/tabular-playground/tree/main   
Кратко о ней: модель DecisionTreeClassifier, обученная на наборе данных о неудачных случаях производства водяных пистолетов

## инструкция для запуска с докером:

### 1) Сборка образа
```bash
docker build -t tabular-mlserver .
```

### 2) Запуск контейнера
```bash
docker run --name tabular -p 8080:8080 tabular-mlserver
```

### 3) Курлы (в другом терминале):
```bash
curl -i http://localhost:8080/v2/health/ready
curl -i http://localhost:8080/v2/models/tabular-playground/ready

curl -sS -H 'content-type: application/json' \
  http://localhost:8080/v2/models/tabular-playground/infer \
  --data-binary @request.json | python3 -m json.tool

curl -i -H 'content-type: application/json'  \
  http://localhost:8080/v2/models/tabular-playground/infer \
  --data-binary @bad.json
```

## Описание докерфайла:
1) взят лёгкий базовый образ slim, версии 3.10 (совместимый с зависимостями модели)
2) установлены нужные енвы:
- PYTHONDONTWRITEBYTECODE=1 - не создавать .pyc файлы (меньше мусора).
- PYTHONUNBUFFERED=1 - логи сразу выводятся в stdout/stderr (для логов).
- MLSERVER_PARALLEL_WORKERS=0 - отключает параллельные воркеры MLServer (MVP, предсказуемое поведение).
3) WORKDIR /app - слой рабочей директории
4) COPY requirements.txt - копируем файл с зависимостями (сделал отдельно, чтобы кэш pip не тормозил при изменении кода)
5) RUN pip install --no-cache-dir -r requirements.txt - устанавливаем зависимости
6) COPY model.py model-settings.json model.pkl ./ - копируем модель и настройки
7) CMD ["mlserver", "start", "."] - запускаем MLServer


## если необходимо запустить локально:
- Важно иметь python версии 3.10-3.11, т.к. у модели есть старая зависимость (scikit-learn v.1.0.2), которая поддерживает только эти версии. На 3.12 упадёт.

### 1) Установка зависимостей
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2) Запуск MLServer локально
```bash
mlserver start .
```

### 3) Курлы (в другом терминале, см. выше).

## под капотом работает вот так:
1) curl шлёт JSON из request.json в MLServer (локалхостовый в нашем случае) на endpoint OIP:
POST /v2/models/tabular-playground/infer
2) MLServer принимает запрос по протоколу V2 и передаёт его в класс TabularPlaygroundModel.predict().
3) внутри predict():
- self.decode_request(payload) смотрит на parameters.content_type="pd" и собирает из массива inputs Pandas DataFrame: одна строка, колонки - по inputs[i].name.
- чекаем, что DataFrame действительно получился, и что есть все REQUIRED_COLS (брал из tabular-playground/train.py). Если нет = 422.
4) self._model.predict(x) зовёт predict() у sklearn-модели (уже прочитана из model.pkl в load()), возвращает предикшон.
5) self.encode_response(y) пакует результат в формат OIP InferenceResponse.

### Прим.: 
- на моём request.json вышло "data: [0]", т.к. модель предсказывает failure (т.е. "0"). По сути значит, что для переданного набора признаков классификатор (DecisionTree в составе Pipeline) отнёс объект к классу 0.

## пример аутпута:
```json
{
  "model_name": "tabular-playground",
  "id": "<uuid>",
  "parameters": { "content_type": "np" },
  "outputs": [
    {
      "name": "output-1",
      "shape": [1, 1],
      "datatype": "INT64",
      "parameters": { "content_type": "np" },
      "data": [0]
    }
  ]
}
```

## коротко про аутпут:
- "name" - стандартное имя первого выхода.
- "shape" - форма выхода. Дал одну строку признаков => получил 1 предикшон.
- "datatype" - тип данных предсказания: 64-битный инт.
- "parameters.content_type" - то же самое, но на уровне конкретного выхода.
- "data" - само предсказание модели, класс в нашем случае, выдаёт 0 / 1.

---

## обработка ошибок
- `400 Bad Request` = некорректный формат запроса / не удалось декодировать инпут дату.
- `422 Unprocessable Entity` = корректный JSON, но не хватает обязательных колонок.
- `500 Internal Server Error` = проблемы загрузки модели или внутренние ошибки сервиса.

---
