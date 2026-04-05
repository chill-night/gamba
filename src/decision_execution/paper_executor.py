"""
Paper executor for simulated paper trading.

Simulates trade execution without connecting to real markets.
Updates SQLite balance and tracks open positions.
"""

import aiosqlite
from datetime import datetime
from pathlib import Path

from src.core.models import TradeSignal, ExecutorBalance
from src.core.exceptions import ExecutorError
from src.decision_execution.base_executor import BaseExecutor
from src.core.logger import get_logger

log = get_logger()


class PaperExecutor(BaseExecutor):
    """
    Paper executor for simulated trading.

    Stores balance and trades in SQLite database. Simulates trade fill at
    fixed price 0.50. Updates balance on each trade.
    """

    def __init__(self, db_path: str, initial_balance: float = 10000.0):
        """
        Initialize paper executor.

        Args:
            db_path: Path to SQLite database file
            initial_balance: Starting balance for paper trading session
        """
        self.db_path = db_path
        self.initial_balance = initial_balance
        self._initialized = False

    async def _ensure_tables(self) -> None:
        """Ensure necessary tables exist in database (one-time only)."""
        if self._initialized:
            return

        try:
            db = await aiosqlite.connect(self.db_path)

            # Create tables
            await db.execute("""
                CREATE TABLE IF NOT EXISTS executor_balance (
                    id INTEGER PRIMARY KEY,
                    session_date TEXT NOT NULL,
                    available_balance REAL NOT NULL,
                    total_balance REAL NOT NULL,
                    daily_pnl REAL NOT NULL,
                    daily_loss_pct REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            await db.execute("""
                CREATE TABLE IF NOT EXISTS paper_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    market_id TEXT NOT NULL,
                    signal TEXT NOT NULL,
                    position_size_usd REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    quantity REAL NOT NULL,
                    executed_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            # Initialize balance if needed
            cursor = await db.execute("SELECT COUNT(*) FROM executor_balance")
            row = await cursor.fetchone()
            if row[0] == 0:
                now = datetime.utcnow().isoformat()
                await db.execute(
                    """
                    INSERT INTO executor_balance
                    (session_date, available_balance, total_balance, daily_pnl, daily_loss_pct, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (now.split("T")[0], self.initial_balance, self.initial_balance, 0.0, 0.0, now, now)
                )

            await db.commit()
            await db.close()
            self._initialized = True

        except Exception as e:
            log.error(f"Failed to initialize tables: {e}")
            raise ExecutorError(f"Database initialization failed: {e}")

    async def execute_trade(self, signal: TradeSignal) -> dict[str, str | float | bool]:
        """
        Execute a simulated trade.

        Simulates a fill at fixed price 0.50, updates balance, records trade in DB.

        Args:
            signal: TradeSignal with market_id, signal (BUY_YES/BUY_NO), position_size_usd

        Returns:
            {
                'success': bool,
                'trade_id': str,
                'fill_price': float (0.50),
                'quantity': float,
                'executed_at': str (ISO 8601)
            }

        Raises:
            ExecutorError: If trade fails
        """
        try:
            await self._ensure_tables()

            # Get current balance
            balance = await self.get_balance()

            # Check sufficient balance
            if signal.position_size_usd > balance.available_balance:
                raise ExecutorError(
                    f"Insufficient balance: need {signal.position_size_usd}, have {balance.available_balance}"
                )

            # Simulate fill price
            fill_price = 0.50
            quantity = signal.position_size_usd / fill_price

            # Record trade in database
            db = await aiosqlite.connect(self.db_path)
            try:
                now = datetime.utcnow().isoformat()

                # Insert trade record
                await db.execute(
                    """
                    INSERT INTO paper_trades
                    (market_id, signal, position_size_usd, entry_price, quantity, executed_at, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (signal.market_id, signal.signal, signal.position_size_usd, fill_price, quantity, now, now)
                )

                # Update balance
                new_available = balance.available_balance - signal.position_size_usd
                new_total = balance.total_balance - signal.position_size_usd

                await db.execute(
                    """
                    UPDATE executor_balance
                    SET available_balance = ?, total_balance = ?, updated_at = ?
                    WHERE id = (SELECT MAX(id) FROM executor_balance)
                    """,
                    (new_available, new_total, now)
                )

                await db.commit()
                await db.close()

            except Exception:
                await db.close()
                raise

            return {
                "success": True,
                "trade_id": f"paper-{signal.market_id}",
                "fill_price": fill_price,
                "quantity": quantity,
                "executed_at": now
            }

        except ExecutorError:
            raise
        except Exception as e:
            log.error(f"Trade execution failed: {e}")
            raise ExecutorError(f"Trade execution failed: {e}")

    async def get_balance(self) -> ExecutorBalance:
        """Get current balance from database."""
        await self._ensure_tables()

        db = await aiosqlite.connect(self.db_path)
        try:
            # Get latest balance
            cursor = await db.execute(
                """
                SELECT available_balance, total_balance, daily_pnl, daily_loss_pct
                FROM executor_balance
                ORDER BY id DESC
                LIMIT 1
                """
            )
            row = await cursor.fetchone()

            if row is None:
                available_balance = self.initial_balance
                total_balance = self.initial_balance
                daily_pnl = 0.0
                daily_loss_pct = 0.0
                open_position_count = 0
            else:
                available_balance, total_balance, daily_pnl, daily_loss_pct = row

                # Get open position count
                cursor = await db.execute(
                    "SELECT COUNT(DISTINCT market_id) FROM paper_trades WHERE 1=1"
                )
                count_row = await cursor.fetchone()
                open_position_count = count_row[0] if count_row else 0

            await db.close()

            return ExecutorBalance(
                available_balance=available_balance,
                total_balance=total_balance,
                open_position_count=open_position_count,
                daily_pnl=daily_pnl,
                daily_loss_pct=daily_loss_pct
            )

        except Exception as e:
            await db.close()
            log.error(f"Failed to get balance: {e}")
            raise ExecutorError(f"Failed to get balance: {e}")

    async def get_open_positions(self) -> list[dict]:
        """Get list of open positions from database."""
        await self._ensure_tables()

        db = await aiosqlite.connect(self.db_path)
        try:
            cursor = await db.execute(
                """
                SELECT DISTINCT market_id, signal, position_size_usd, entry_price, quantity
                FROM paper_trades
                ORDER BY executed_at DESC
                """
            )
            rows = await cursor.fetchall()

            positions = []
            for row in rows:
                market_id, signal, position_size_usd, entry_price, quantity = row
                positions.append({
                    "market_id": market_id,
                    "outcome": "YES" if signal == "BUY_YES" else "NO",
                    "quantity": quantity,
                    "entry_price": entry_price,
                    "current_price": 0.50,
                    "unrealized_pnl": 0.0
                })

            await db.close()
            return positions

        except Exception as e:
            await db.close()
            log.error(f"Failed to get positions: {e}")
            raise ExecutorError(f"Failed to get positions: {e}")

    async def check_settlement(self, market_id: str) -> dict | None:
        """Check if a market has settled (stub returns None for paper trading)."""
