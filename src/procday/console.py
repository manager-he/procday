from procday.service.service import Service

class Console:
    def __init__(self, service: Service) -> None:
        self.service = service

    def read_instruction(self) -> int:
        user_input = input("Enter 1 for view all users, q to quit: \n")
        if user_input.strip() == 'q':
            return -1
        return int(user_input.strip())

    def run(self):
        while True:
            instr = self.read_instruction()
            if instr == -1:
                print("Goodbye !")
                break
            elif instr == 1:
                print(self.service.get_user_names([1,2,3]))