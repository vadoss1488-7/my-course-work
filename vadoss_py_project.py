import sqlite3
from typing import List, Tuple, Optional

import PySimpleGUI as sg  # type: ignore

DB_PATH = "database.db"


# =========================
# Рівень доступу до даних (DAL)
# =========================
def _fetchall(query: str, params: tuple = ()) -> List[sqlite3.Row]:
    """Виконати SELECT і повернути всі рядки як sqlite3.Row."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(query, params).fetchall()


def _fetchone(query: str, params: tuple = ()) -> Optional[sqlite3.Row]:
    """Виконати SELECT і повернути один рядок (або None)."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(query, params).fetchone()


def _execute(query: str, params: tuple = ()) -> int:
    """Виконати INSERT/UPDATE/DELETE і повернути lastrowid (0 якщо не застосовується)."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(query, params)
        conn.commit()
        return cur.lastrowid or 0


def get_classes() -> List[Tuple[int, str]]:
    rows = _fetchall("SELECT ClassID, ClassName FROM Classes ORDER BY ClassName;")
    return [(int(r["ClassID"]), (r["ClassName"] or "").strip()) for r in rows]


def get_subclasses(class_id: int) -> List[Tuple[int, str]]:
    rows = _fetchall(
        "SELECT SubclassID, SubclassName FROM Subclasses WHERE ClassID = ? ORDER BY SubclassName;",
        (class_id,),
    )
    return [(int(r["SubclassID"]), (r["SubclassName"] or "").strip()) for r in rows]


def get_items_for_subclass(subclass_id: int) -> List[Tuple[int, str, Optional[int], Optional[int]]]:
    """Повертає товари з характеристиками (quantity, cost)."""
    rows = _fetchall(
        """
        SELECT i.ItemID, i.ItemName, ic.quantity, ic.cost
        FROM Items AS i
        LEFT JOIN ItemCharacteristics AS ic ON ic.ItemID = i.ItemID
        WHERE i.SubclassID = ?
        ORDER BY i.ItemName;
        """,
        (subclass_id,),
    )
    return [
        (int(r["ItemID"]), (r["ItemName"] or "").strip(), r["quantity"], r["cost"])
        for r in rows
    ]


def get_item_characteristics(item_id: int) -> Tuple[Optional[int], Optional[int]]:
    row = _fetchone(
        "SELECT quantity, cost FROM ItemCharacteristics WHERE ItemID = ?;",
        (item_id,),
    )
    if row is None:
        return None, None
    return row["quantity"], row["cost"]


def update_item(
    item_id: int,
    new_name: str,
    new_subclass_id: int,
    new_quantity: int,
    new_cost: int,
) -> None:
    _execute("UPDATE Items SET ItemName = ?, SubclassID = ? WHERE ItemID = ?;", (new_name, new_subclass_id, item_id))

    # Якщо характеристики ще не створені — додаємо; інакше оновлюємо
    exists = _fetchone("SELECT 1 FROM ItemCharacteristics WHERE ItemID = ?;", (item_id,))
    if exists:
        _execute(
            "UPDATE ItemCharacteristics SET quantity = ?, cost = ? WHERE ItemID = ?;",
            (new_quantity, new_cost, item_id),
        )
    else:
        _execute(
            "INSERT INTO ItemCharacteristics (quantity, cost, ItemID) VALUES (?, ?, ?);",
            (new_quantity, new_cost, item_id),
        )


def add_item(
    subclass_id: int, name: str, quantity: int, cost: int
) -> int:
    """Створює товар і його характеристики. Повертає новий ItemID."""
    new_item_id = _execute(
        "INSERT INTO Items (ItemName, SubclassID) VALUES (?, ?);",
        (name, subclass_id),
    )
    _execute(
        "INSERT INTO ItemCharacteristics (quantity, cost, ItemID) VALUES (?, ?, ?);",
        (quantity, cost, new_item_id),
    )
    return new_item_id


# =========================
# Хелпери для UI
# =========================
def only_names(pairs: List[Tuple[int, str]]) -> List[List[str]]:
    """Перетворює список (id, name) у рядки таблиці з одним стовпцем — лише назва."""
    return [[name] for _, name in pairs]


def items_to_table_rows(items: List[Tuple[int, str, Optional[int], Optional[int]]]) -> List[List[str]]:
    rows = []
    for _id, name, qty, cost in items:
        rows.append([name, str(qty) if qty is not None else "", str(cost) if cost is not None else ""])
    return rows


# =========================
# Ключі елементів
# =========================
K = {
    # перегляд
    "CLASSES_SHOW": "-CLASSES_SHOW-",
    "SUBCLASSES_SHOW": "-SUBCLASSES_SHOW-",
    "ITEMS_SHOW": "-ITEMS_SHOW-",
    # редагування
    "CLASSES_EDIT": "-CLASSES_EDIT-",
    "SUBCLASSES_EDIT": "-SUBCLASSES_EDIT-",
    "ITEMS_EDIT_COMBO": "-ITEMS_EDIT_COMBO-",
    "NAME_EDIT": "-NAME_EDIT-",
    "QTY_EDIT": "-QTY_EDIT-",
    "COST_EDIT": "-COST_EDIT-",
    "SAVE": "-SAVE-",
    # додавання
    "CLASSES_ADD": "-CLASSES_ADD-",
    "SUBCLASSES_ADD": "-SUBCLASSES_ADD-",
    "NAME_ADD": "-NAME_ADD-",
    "QTY_ADD": "-QTY_ADD-",
    "COST_ADD": "-COST_ADD-",
    "ADD": "-ADD-",
}


# =========================
# Розмітка вікна
# =========================
def build_window() -> sg.Window:
    sg.theme("DarkTeal12")

    classes = get_classes()

    # -------- Вкладка: Перегляд --------
    layout_show = [
        [
            sg.Column(
                [
                    [
                        sg.Table(
                            values=only_names(classes),
                            headings=["Класи"],
                            justification="c",
                            key=K["CLASSES_SHOW"],
                            enable_events=True,
                            auto_size_columns=True,
                            expand_x=True,
                            expand_y=True,
                        ),
                        sg.Table(
                            values=[],  # заповниться після вибору класу
                            headings=["Підкласи"],
                            justification="c",
                            key=K["SUBCLASSES_SHOW"],
                            enable_events=True,
                            auto_size_columns=True,
                            expand_x=True,
                            expand_y=True,
                        ),
                    ]
                ],
                expand_x=True,
                expand_y=True,
            )
        ],
        [
            sg.Table(
                values=[],
                headings=["Товар", "Кількість", "Ціна"],
                key=K["ITEMS_SHOW"],
                justification="c",
                auto_size_columns=True,
                expand_x=True,
                expand_y=True,
            )
        ],
    ]

    # -------- Вкладка: Редагування --------
    layout_edit = [
        [
            sg.Table(
                values=only_names(classes),
                headings=["Класи"],
                justification="c",
                key=K["CLASSES_EDIT"],
                enable_events=True,
                auto_size_columns=True,
                expand_x=True,
                expand_y=True,
            ),
            sg.Table(
                values=[],
                headings=["Підкласи"],
                justification="c",
                key=K["SUBCLASSES_EDIT"],
                enable_events=True,
                auto_size_columns=True,
                expand_x=True,
                expand_y=True,
            ),
        ],
        [sg.Combo(values=[], size=(60, 1), key=K["ITEMS_EDIT_COMBO"], enable_events=True, readonly=True, expand_x=True)],
        [
            sg.Input(size=(60, 1), key=K["NAME_EDIT"]),
            sg.Input(size=(10, 1), key=K["QTY_EDIT"]),
            sg.Input(size=(10, 1), key=K["COST_EDIT"]),
            sg.Button("Зберегти", key=K["SAVE"]),
        ],
    ]

    # -------- Вкладка: Додавання --------
    layout_add = [
        [
            sg.Table(
                values=only_names(classes),
                headings=["Класи"],
                justification="c",
                key=K["CLASSES_ADD"],
                enable_events=True,
                auto_size_columns=True,
                expand_x=True,
                expand_y=True,
            ),
            sg.Table(
                values=[],
                headings=["Підкласи"],
                justification="c",
                key=K["SUBCLASSES_ADD"],
                enable_events=True,
                auto_size_columns=True,
                expand_x=True,
                expand_y=True,
            ),
        ],
        [
            sg.Input(tooltip="Назва товару", size=(60, 1), key=K["NAME_ADD"]),
            sg.Input(tooltip="Кількість", size=(10, 1), key=K["QTY_ADD"]),
            sg.Input(tooltip="Ціна", size=(10, 1), key=K["COST_ADD"]),
            sg.Button("Додати", key=K["ADD"]),
        ],
    ]

    layout = [
        [
            sg.TabGroup(
                [
                    [sg.Tab("Перегляд", layout_show, expand_x=True, expand_y=True),
                     sg.Tab("Редагування", layout_edit, expand_x=True, expand_y=True),
                     sg.Tab("Додавання", layout_add, expand_x=True, expand_y=True)]
                ],
                expand_x=True,
                expand_y=True,
            )
        ]
    ]

    window = sg.Window(
        "Менеджер інвентарю",
        layout,
        finalize=True,
        size=(1050, 600),
        resizable=True,
        use_default_focus=False,
    )
    window.set_min_size((700, 450))
    return window


# =========================
# Логіка застосунку
# =========================
def run():
    window = build_window()

    # Відповідність індексу рядка таблиці -> (id, name)
    classes = get_classes()
    subclasses_show: List[Tuple[int, str]] = []
    subclasses_edit: List[Tuple[int, str]] = []
    subclasses_add: List[Tuple[int, str]] = []

    items_for_edit: List[Tuple[int, str, Optional[int], Optional[int]]] = []  # для випадаючого списку

    selected = {
        "class_show_id": None,
        "subclass_show_id": None,
        "class_edit_id": None,
        "subclass_edit_id": None,
        "selected_item_id": None,
        "class_add_id": None,
        "subclass_add_id": None,
    }

    def _safe_get_index(value_list: List[int]) -> Optional[int]:
        return value_list[0] if value_list else None

    while True:
        event, values = window.read()
        if event in (sg.WINDOW_CLOSED, None):
            break

        try:
            # ----- Вкладка «Перегляд» -----
            if event == K["CLASSES_SHOW"]:
                idx = _safe_get_index(values[K["CLASSES_SHOW"]])
                if idx is None:
                    continue
                selected["class_show_id"] = classes[idx][0]
                subclasses_show = get_subclasses(selected["class_show_id"])
                window[K["SUBCLASSES_SHOW"]].update(values=only_names(subclasses_show))
                window[K["ITEMS_SHOW"]].update(values=[])

            elif event == K["SUBCLASSES_SHOW"]:
                idx = _safe_get_index(values[K["SUBCLASSES_SHOW"]])
                if idx is None:
                    continue
                selected["subclass_show_id"] = subclasses_show[idx][0]
                items = get_items_for_subclass(selected["subclass_show_id"])
                window[K["ITEMS_SHOW"]].update(values=items_to_table_rows(items))

            # ----- Вкладка «Редагування» -----
            elif event == K["CLASSES_EDIT"]:
                idx = _safe_get_index(values[K["CLASSES_EDIT"]])
                if idx is None:
                    continue
                selected["class_edit_id"] = classes[idx][0]
                subclasses_edit = get_subclasses(selected["class_edit_id"])
                window[K["SUBCLASSES_EDIT"]].update(values=only_names(subclasses_edit))
                window[K["ITEMS_EDIT_COMBO"]].update(values=[], value="")

            elif event == K["SUBCLASSES_EDIT"]:
                idx = _safe_get_index(values[K["SUBCLASSES_EDIT"]])
                if idx is None:
                    continue
                selected["subclass_edit_id"] = subclasses_edit[idx][0]
                items_for_edit = get_items_for_subclass(selected["subclass_edit_id"])
                window[K["ITEMS_EDIT_COMBO"]].update(values=[name for _, name, *_ in items_for_edit], value="")

            elif event == K["ITEMS_EDIT_COMBO"]:
                name = values[K["ITEMS_EDIT_COMBO"]]
                if not name:
                    continue
                # знайдемо за назвою вибраний товар
                match = next((t for t in items_for_edit if t[1] == name), None)
                if not match:
                    continue
                item_id, item_name, qty, cost = match
                selected["selected_item_id"] = item_id
                window[K["NAME_EDIT"]].update(item_name)
                window[K["QTY_EDIT"]].update("" if qty is None else str(qty))
                window[K["COST_EDIT"]].update("" if cost is None else str(cost))

            elif event == K["SAVE"]:
                if not (selected["selected_item_id"] and selected["subclass_edit_id"]):
                    sg.popup("Виберіть клас/підклас і товар для редагування.")
                    continue

                item_name = values[K["NAME_EDIT"]].strip()
                qty_str = values[K["QTY_EDIT"]].strip()
                cost_str = values[K["COST_EDIT"]].strip()

                if not item_name or not qty_str or not cost_str:
                    sg.popup("Заповніть назву, кількість і ціну.")
                    continue

                try:
                    qty = int(qty_str)
                    cost = int(cost_str)
                except ValueError:
                    sg.popup("Кількість і ціна мають бути цілими числами.")
                    continue

                update_item(
                    item_id=selected["selected_item_id"],
                    new_name=item_name,
                    new_subclass_id=selected["subclass_edit_id"],
                    new_quantity=qty,
                    new_cost=cost,
                )
                sg.popup("Зміни збережено.")

            # ----- Вкладка «Додавання» -----
            elif event == K["CLASSES_ADD"]:
                idx = _safe_get_index(values[K["CLASSES_ADD"]])
                if idx is None:
                    continue
                selected["class_add_id"] = classes[idx][0]
                subclasses_add = get_subclasses(selected["class_add_id"])
                window[K["SUBCLASSES_ADD"]].update(values=only_names(subclasses_add))

            elif event == K["SUBCLASSES_ADD"]:
                idx = _safe_get_index(values[K["SUBCLASSES_ADD"]])
                if idx is None:
                    continue
                selected["subclass_add_id"] = subclasses_add[idx][0]

            elif event == K["ADD"]:
                if not selected["subclass_add_id"]:
                    sg.popup("Виберіть клас і підклас.")
                    continue

                name = values[K["NAME_ADD"]].strip()
                qty_str = values[K["QTY_ADD"]].strip()
                cost_str = values[K["COST_ADD"]].strip()

                if not name or not qty_str or not cost_str:
                    sg.popup("Заповніть назву, кількість і ціну.")
                    continue

                try:
                    qty = int(qty_str)
                    cost = int(cost_str)
                except ValueError:
                    sg.popup("Кількість і ціна мають бути цілими числами.")
                    continue

                new_id = add_item(selected["subclass_add_id"], name, qty, cost)
                sg.popup(f"Товар додано (ID: {new_id}).")
                # очистити поля
                window[K["NAME_ADD"]].update("")
                window[K["QTY_ADD"]].update("")
                window[K["COST_ADD"]].update("")

        except Exception as e:
            sg.popup(f"Помилка: {e}")

    window.close()


if __name__ == "__main__":
    run()

