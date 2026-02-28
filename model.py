import os
import pickle

import pandas as pd
from mlserver import MLModel
from mlserver.errors import InferenceError, MLServerError
from mlserver.types import InferenceRequest, InferenceResponse

REQUIRED_COLS = [
    "product_code",
    "attribute_0",
    "attribute_1",
    "loading",
    *[f"measurement_{i}" for i in range(3, 18)],
]


class TabularPlaygroundModel(MLModel):
    async def load(self) -> bool:
        uri = getattr(self.settings.parameters, "uri", None)
        if not uri:
            raise MLServerError("не хватает параметров в model-settings.json", 500)

        if not os.path.exists(uri):
            raise MLServerError(f"не найдена моделька: {uri}", 500)

        with open(uri, "rb") as f:
            self._model = pickle.load(f)

        self.ready = True
        return True

    async def predict(self, payload: InferenceRequest) -> InferenceResponse:
        try:
            x = self.decode_request(payload)
        except Exception as e:
            raise InferenceError(f"бэд реквест: {e}")

        if not isinstance(x, pd.DataFrame):
            raise InferenceError("ожидался Pandas DataFrame")

        missing = [c for c in REQUIRED_COLS if c not in x.columns]
        if missing:
            raise MLServerError(f"не хватает обязательных колонок: {missing}", 422)

        try:
            y = self._model.predict(x)
        except Exception as e:
            raise InferenceError(f"инференс не прошел: {e}")

        return self.encode_response(y)
