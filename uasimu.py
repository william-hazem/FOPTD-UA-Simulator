# Simulador de um sistema de primeira ordem com atraso (FOPTD) com interface OPC UA

from opcua import Server, ua
from datetime import datetime
import time
import threading
import numpy as np
from collections import deque

# ====================================================
# Classe do processo dinâmico (FOPDT)
# ====================================================
class DynamicProcess:
    """
        Sistema dinâmico aproximado por um sistema sistema de primeira ordem com atraso discretizado
    """
    def __init__(self, gain, delay, time_constant, Ts):
        """
            Inicializa os parâmetros do processo

            Parameter
            ----
            gain: float
                Ganho estático
            delay: float
                Atraso de resposta / tempo morto do processo
            tau: float
                Constante de tempo do processo
            Ts: float
                Tempo de amostragem / discretização do processo
        """
        self.G0 = gain
        self.L = delay
        self.tau = time_constant
        self.Ts = Ts

        self.delay_steps = int(np.round(self.L / self.Ts))
        self.u_buffer = deque([0.0] * (self.delay_steps + 1), maxlen=self.delay_steps + 1)
        self.y = 0.0
        self.alpha = np.exp(-self.Ts / self.tau)

    def step(self, u):
        """
            Simula um passo dado a entrada do sistema u
            
            Parameter
            ---
            u: float
                Entrada atual do sistema
            y: float
                Saída calculada do sistema dado u e as entradas anteriores

        """
        self.u_buffer.append(u)
        u_delayed = self.u_buffer[0]
        self.y = self.alpha * self.y + (1 - self.alpha) * self.G0 * u_delayed
        return self.y

    def reset(self):
        """
            Reseta o estado do sistema
        """
        self.u_buffer = deque([0.0] * (self.delay_steps + 1), maxlen=self.delay_steps + 1)
        self.y = 0.0


# ====================================================
# Criação do servidor OPC UA
# ====================================================
server = Server()
server.set_endpoint("opc.tcp://0.0.0.0:4846")
server.set_server_name("Servidor OPC UA - Processo Dinâmico")

uri = "http://examples.opcua.python"
idx = server.register_namespace(uri)

# Nó raiz do processo
objects = server.get_objects_node()
process_obj = objects.add_object(idx, "Processo")

# Nó de entrada (manipulada pelo cliente)
u_node = process_obj.add_variable(idx, "Entrada", 0.0, ua.VariantType.Float)
u_node.set_writable()  # cliente pode alterar

# Nó de saída (atualizado pelo processo)
y_node = process_obj.add_variable(idx, "Saida", 0.0, ua.VariantType.Float)
y_node.set_writable(False)

# ====================================================
# Inicializa o modelo de processo
# ====================================================
Ts_process = 0.1     # tempo de amostragem interno (100 ms)
Ts_input = 1.0       # tempo de leitura da entrada (1 s)
process = DynamicProcess(gain=1.0, delay=10, time_constant=5, Ts=Ts_process)

# Variável global para a entrada atual
u_current = 0.0
running = True

# ====================================================
# Thread do processo (atualização a cada Ts_process)
# ====================================================
def process_loop():
    global u_current
    while running:
        # Calcula nova saída
        y = process.step(u_current / 100 + 0.5) + 0.5
        y_node.set_value(y)
        time.sleep(Ts_process)

# ====================================================
# Thread de leitura da entrada (a cada Ts_input)
# ====================================================
def input_loop():
    global u_current
    while running:
        try:
            u_current = u_node.get_value()
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Entrada = {u_current:.2f}")
        except Exception as e:
            print("Erro ao ler entrada:", e)
        time.sleep(Ts_input)

# ====================================================
# Execução principal
# ====================================================
server.start()
print("Servidor OPC UA iniciado em opc.tcp://localhost:4846")
print("Nó 'Entrada' (Float) e 'Saida' (Float) criados.")
print("Pressione Ctrl+C para encerrar.\n")

try:
    # Inicia as threads
    t1 = threading.Thread(target=process_loop, daemon=True)
    t2 = threading.Thread(target=input_loop, daemon=True)
    t1.start()
    t2.start()

    while True:
        y_val = y_node.get_value()
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Saída = {y_val:.3f}")
        time.sleep(1)

except KeyboardInterrupt:
    print("\nEncerrando servidor...")
finally:
    running = False
    time.sleep(0.2)
    server.stop()
    print("Servidor parado.")
