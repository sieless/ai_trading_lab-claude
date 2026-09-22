# ============================================
# ML ENGINE - XGBoost + Random Forest Ensemble
# Optional LSTM for sequence prediction
# Feature engineering pipeline with
# auto-retrain trigger
# ============================================

import json
import os
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---- Optional Deep Learning ----
_HAS_TORCH = False
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    _HAS_TORCH = True
except ImportError:
    pass

# ---- Required ML ----
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, mean_squared_error
import xgboost as xgb

DATA_DIR = Path("research/historical_data")
MODEL_DIR = Path("agents/models")
DATA_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

# ============================================
# FEATURE ENGINEERING
# ============================================
class FeatureEngine:
    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        # Price-based features
        df['returns_1'] = df['close'].pct_change(1)
        df['returns_5'] = df['close'].pct_change(5)
        df['returns_20'] = df['close'].pct_change(20)
        df['high_low_ratio'] = (df['high'] - df['low']) / df['close']
        df['close_open_ratio'] = (df['close'] - df['open']) / df['open']

        # Moving averages
        df['sma_5'] = df['close'].rolling(5).mean()
        df['sma_10'] = df['close'].rolling(10).mean()
        df['sma_20'] = df['close'].rolling(20).mean()
        df['sma_50'] = df['close'].rolling(50).mean()
        df['ema_12'] = df['close'].ewm(span=12).mean()
        df['ema_26'] = df['close'].ewm(span=26).mean()

        # Price position relative to MAs
        df['close_sma_20'] = df['close'] / df['sma_20'] - 1
        df['close_sma_50'] = df['close'] / df['sma_50'] - 1
        df['sma_5_20'] = df['sma_5'] / df['sma_20'] - 1
        df['sma_20_50'] = df['sma_20'] / df['sma_50'] - 1

        # RSI
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        df['rsi_14'] = 100 - (100 / (1 + rs))

        # MACD
        df['macd'] = df['ema_12'] - df['ema_26']
        df['macd_signal'] = df['macd'].ewm(span=9).mean()
        df['macd_hist'] = df['macd'] - df['macd_signal']

        # Bollinger Bands
        bb_sma = df['close'].rolling(20).mean()
        bb_std = df['close'].rolling(20).std()
        df['bb_upper'] = bb_sma + 2 * bb_std
        df['bb_lower'] = bb_sma - 2 * bb_std
        df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['close']
        df['bb_position'] = (df['close'] - bb_sma) / (2 * bb_std).replace(0, np.nan)

        # ATR
        df['atr'] = (df['high'] - df['low']).rolling(14).mean()

        # Volume features
        if 'volume' in df.columns:
            df['volume_sma'] = df['volume'].rolling(20).mean()
            df['volume_ratio'] = df['volume'] / df['volume_sma'].replace(0, np.nan)

        # Target: next period direction
        df['target_binary'] = (df['close'].shift(-1) > df['close']).astype(int)
        df['target_return'] = df['close'].pct_change(-1)

        df.dropna(inplace=True)
        return df

# ============================================
# OPTIONAL LSTM MODEL
# ============================================
class LSTMPredictor:
    def __init__(self, input_size: int = 20, hidden_size: int = 64, seq_length: int = 20):
        if not _HAS_TORCH:
            raise ImportError("PyTorch not installed. Install with: pip install torch")
        self.seq_length = seq_length
        self.hidden_size = hidden_size
        self.model = _LSTMNet(input_size, hidden_size)
        self.criterion = nn.MSELoss()
        self.optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.scaler = StandardScaler()

    def fit(self, X: np.ndarray, y: np.ndarray, epochs: int = 50, verbose: bool = False):
        X_seq = self._create_sequences(X)
        y_seq = y[self.seq_length - 1:]
        if len(X_seq) == 0: return

        X_tensor = torch.tensor(X_seq, dtype=torch.float32)
        y_tensor = torch.tensor(y_seq, dtype=torch.float32).view(-1, 1)

        for epoch in range(epochs):
            self.optimizer.zero_grad()
            output = self.model(X_tensor)
            loss = self.criterion(output, y_tensor)
            loss.backward()
            self.optimizer.step()
            if verbose and epoch % 10 == 0:
                print(f"  LSTM epoch {epoch}: loss {loss.item():.6f}")

    def predict(self, X: np.ndarray) -> np.ndarray:
        X_seq = self._create_sequences(X)
        if len(X_seq) == 0: return np.array([])
        X_tensor = torch.tensor(X_seq, dtype=torch.float32)
        with torch.no_grad():
            return self.model(X_tensor).numpy().flatten()

    def _create_sequences(self, X: np.ndarray) -> np.ndarray:
        if len(X) < self.seq_length: return np.array([])
        return np.array([X[i:i + self.seq_length] for i in range(len(X) - self.seq_length + 1)])


if _HAS_TORCH:
    class _LSTMNet(nn.Module):  # noqa: F811
        def __init__(self, input_size: int, hidden_size: int):
            super().__init__()
            self.lstm = nn.LSTM(input_size, hidden_size, batch_first=True)
            self.fc = nn.Linear(hidden_size, 1)

        def forward(self, x):
            out, _ = self.lstm(x)
            out = self.fc(out[:, -1, :])
            return out
else:
    class _LSTMNet:  # placeholder when torch not installed
        pass


# ============================================
# MAIN ML ENGINE
# ============================================
class MLEngine:
    def __init__(self):
        self.feature_engine = FeatureEngine()
        self.scaler = StandardScaler()
        self.xgb_model: Optional[xgb.XGBClassifier] = None
        self.rf_model: Optional[RandomForestClassifier] = None
        self.lstm_model: Optional[LSTMPredictor] = None
        self._feature_cols: list = []
        self._trained = False
        self._last_train_time = 0
        self._train_count = 0
        self._accuracy = 0.0

    def self_test(self) -> str:
        sklearn_ok = True
        xgb_ok = True
        torch_ok = _HAS_TORCH

        parts = []
        if sklearn_ok: parts.append("scikit-learn=OK")
        if xgb_ok: parts.append("XGBoost=OK")
        parts.append(f"PyTorch={'OK' if torch_ok else 'N/A (optional)'}")

        from config import NVIDIA_API_KEY as _nv_key
        nvidia_available = bool(_nv_key)
        parts.append(f"NVIDIA={'OK' if nvidia_available else 'N/A'}")

        return f"MLEngine: {' | '.join(parts)}"

    def prepare_data(self, df: pd.DataFrame) -> tuple:
        df_feat = self.feature_engine.engineer_features(df)
        exclude = ['target_binary', 'target_return', 'time', 'open', 'high', 'low', 'close']
        self._feature_cols = [c for c in df_feat.columns if c not in exclude]

        X = df_feat[self._feature_cols].values
        y_class = df_feat['target_binary'].values

        return X, y_class, df_feat

    def train(self, df: pd.DataFrame) -> dict:
        X, y, df_feat = self.prepare_data(df)
        self._feature_cols = [c for c in df_feat.columns if c not in
                               ['target_binary', 'target_return', 'time', 'open', 'high', 'low', 'close']]

        if len(X) < 100:
            return {"status": "insufficient_data", "samples": len(X)}

        X_scaled = self.scaler.fit_transform(X)
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42
        )

        self.xgb_model = xgb.XGBClassifier(
            n_estimators=100, max_depth=5, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8,
            use_label_encoder=False, eval_metric='logloss',
            random_state=42
        )
        self.xgb_model.fit(X_train, y_train)
        xgb_pred = self.xgb_model.predict(X_test)
        xgb_acc = accuracy_score(y_test, xgb_pred)

        self.rf_model = RandomForestClassifier(
            n_estimators=100, max_depth=8,
            random_state=42, n_jobs=-1
        )
        self.rf_model.fit(X_train, y_train)
        rf_pred = self.rf_model.predict(X_test)
        rf_acc = accuracy_score(y_test, rf_pred)

        # Ensemble: weighted average
        ensemble_pred = (self.xgb_model.predict_proba(X_test)[:, 1] +
                        self.rf_model.predict_proba(X_test)[:, 1]) / 2
        ensemble_acc = accuracy_score(y_test, (ensemble_pred > 0.5).astype(int))

        self._trained = True
        self._last_train_time = time.time()
        self._train_count += 1
        self._accuracy = ensemble_acc

        result = {
            "status": "success",
            "xgb_accuracy": float(xgb_acc),
            "rf_accuracy": float(rf_acc),
            "ensemble_accuracy": float(ensemble_acc),
            "training_samples": len(X_train),
            "test_samples": len(X_test),
            "feature_count": len(self._feature_cols),
        }

        logger.info(f"ML Engine trained: ensemble acc={ensemble_acc:.3f}, "
                    f"xgb={xgb_acc:.3f}, rf={rf_acc:.3f}")
        return result

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if not self._trained or self.xgb_model is None:
            return np.array([])

        df_feat = self.feature_engine.engineer_features(df)
        X = df_feat[self._feature_cols].values if self._feature_cols else np.array([])
        if len(X) == 0: return np.array([])

        X_scaled = self.scaler.transform(X)

        xgb_prob = self.xgb_model.predict_proba(X_scaled)[:, 1]
        rf_prob = self.rf_model.predict_proba(X_scaled)[:, 1]

        ensemble_prob = (xgb_prob + rf_prob) / 2
        return ensemble_prob

    def should_retrain(self, min_samples: int = 100,
                       max_age_hours: int = 24,
                       min_accuracy: float = 0.51) -> bool:
        if not self._trained:
            return True

        age_hours = (time.time() - self._last_train_time) / 3600
        if age_hours > max_age_hours:
            logger.info(f"Retrain trigger: model age {age_hours:.1f}h > {max_age_hours}h")
            return True

        if self._accuracy < min_accuracy:
            logger.info(f"Retrain trigger: accuracy {self._accuracy:.3f} < {min_accuracy}")
            return True

        return False

    def save(self, path: Optional[Path] = None):
        if not self._trained: return
        import joblib
        path = path or MODEL_DIR / "ml_engine.pkl"
        joblib.dump({
            'xgb_model': self.xgb_model,
            'rf_model': self.rf_model,
            'scaler': self.scaler,
            'feature_cols': self._feature_cols,
            'accuracy': self._accuracy,
            'train_count': self._train_count,
            'trained': self._trained
        }, path)
        logger.info(f"ML Engine saved to {path}")

    def load(self, path: Optional[Path] = None):
        import joblib
        path = path or MODEL_DIR / "ml_engine.pkl"
        if not path.exists():
            logger.warning(f"No saved model at {path}")
            return False
        data = joblib.load(path)
        self.xgb_model = data['xgb_model']
        self.rf_model = data['rf_model']
        self.scaler = data['scaler']
        self._feature_cols = data['feature_cols']
        self._accuracy = data['accuracy']
        self._train_count = data['train_count']
        self._trained = data['trained']
        logger.info(f"ML Engine loaded from {path} (acc: {self._accuracy:.3f})")
        return True


# ============================================
# AUTO-TRAINING LOOP
# ============================================
def auto_train_loop(interval_minutes: int = 60):
    engine = MLEngine()
    engine.load()

    print("ML Engine auto-train loop started")
    while True:
        try:
            csv_files = list(DATA_DIR.glob("*.csv"))
            if not csv_files:
                print(f"  No training data in {DATA_DIR}")
                time.sleep(interval_minutes * 60)
                continue

            df_list = []
            for f in csv_files:
                try:
                    df = pd.read_csv(f, parse_dates=['time'] if 'time' in pd.read_csv(f, nrows=1).columns else None)
                    df_list.append(df)
                except Exception as e:
                    print(f"  Error reading {f}: {e}")

            if not df_list:
                time.sleep(interval_minutes * 60)
                continue

            df_all = pd.concat(df_list, ignore_index=True)

            if engine.should_retrain():
                print(f"  Training on {len(df_all)} rows from {len(csv_files)} files")
                result = engine.train(df_all)
                print(f"  Result: {json.dumps(result, indent=2)}")
                engine.save()
            else:
                print(f"  Model is current. Next check in {interval_minutes}min")

            time.sleep(interval_minutes * 60)

        except KeyboardInterrupt:
            print("\nML Engine stopped")
            break
        except Exception as e:
            print(f"ML Engine error: {e}")
            time.sleep(60)


if __name__ == "__main__":
    engine = MLEngine()
    print(engine.self_test())
