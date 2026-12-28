#Вот код, чтобы быстро посчитать на python (можно напрямую копировать-вставить как код):
import math

def calculate_hit_chance(attack_chance: int, block_chance: int) -> int:
    """
    Возвращает вероятность попадания (0..100) по формуле из CombatController.java.
    """
    n = 50          # константа n из Java
    F = 40          # константа F из Java

    c = attack_chance - block_chance

    # В Java используется float (32-битная точность), в Python float = double.
    # Для подавляющего большинства случаев разница в конечном результате отсутствует.
    two_divided_by_pi = 2.0 / math.pi
    hit_chance_float = 50.0 * (1.0 + two_divided_by_pi * math.atan((c - n) / F))

    # Приведение к int отбрасывает дробную часть, как это делает (int) в Java.
    return int(hit_chance_float)

if __name__ == "__main__":
    try:
        attack = int(input("Введите шанс атаки атакующего: "))
        block  = int(input("Введите шанс блока цели: "))
    except ValueError:
        print("Ошибка: необходимо ввести целые числа.")
    else:
        chance = calculate_hit_chance(attack, block)
        # Дополнительная гарантия, что значение находится в допустимых пределах.
        if chance < 0:
            chance = 0
        elif chance > 100:
            chance = 100
        print(f"Реальный шанс попадания: {chance}%")