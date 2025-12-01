#EN ESTA VERSION SI QUITAMOS LOS SIMBOLOS +
import os
import re
import subprocess
import json

def get_active_domains():
    """Obtiene dominios activos usando WHMAPI"""
    try:
        cmd = ["whmapi1", "listaccts", "--output=json"]
        result = subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True
        )
        data = json.loads(result.stdout)
        return sorted(acc['domain'] for acc in data['data']['acct'])
    except Exception as e:
        print(f"Error obteniendo dominios: {str(e)}")
        exit(1)

def normalize_spaces(spf_record):
    """Normaliza los espacios en el registro SPF"""
    return re.sub(r'\s+', ' ', spf_record).strip()

def modify_spf(zone_file, action):
    """Modifica el registro SPF con manejo adecuado de espacios"""
    try:
        with open(zone_file, 'r+') as f:
            content = f.read()

            # Regex mejorada para manejar espacios
            spf_regex = r'(.*IN\s+TXT\s+"v=spf1\b)(.*?)([~\-?]all"\s*)$'

            match = re.search(spf_regex, content, re.IGNORECASE | re.MULTILINE)
            if not match:
                return (False, "no se encontró registro SPF válido")

            prefix, middle_part, suffix = match.groups()
            original_middle = middle_part.strip()

            if action == 'add':
                if "include:relay.mailbaby.net" in original_middle:
                    return (False, "ya tiene include:relay.mailbaby.net")

                # Agregamos con espacios normalizados
                new_middle = f" {original_middle} include:relay.mailbaby.net "

                # *** AQUÍ se eliminan todos los '+' del SPF ***
                # Esto convierte, por ejemplo:
                #   v=spf1 +a +mx +ip4:1.2.3.4 ~all
                # en:
                #   v=spf1 a mx ip4:1.2.3.4 ~all
                new_middle = re.sub(r'\+', '', new_middle)

                action_msg = "agregado"

            elif action == 'remove':
                if "include:relay.mailbaby.net" not in original_middle:
                    return (False, "no tiene include:relay.mailbaby.net")

                # Eliminamos incluyendo espacios circundantes
                new_middle = re.sub(
                    r'\s*include:relay\.mailbaby\.net\s*',
                    ' ',
                    original_middle,
                    flags=re.IGNORECASE
                )
                action_msg = "eliminado"

            # Normalizamos espacios y reconstruimos
            new_middle_normalized = normalize_spaces(new_middle)
            new_content = (
                content[:match.start()]
                + prefix
                + " "
                + new_middle_normalized
                + " "
                + suffix
                + content[match.end():]
            )

            # Normalizamos espacios dobles en todo el contenido
            new_content = re.sub(r'("v=spf1)\s+', r'\1 ', new_content)
            new_content = re.sub(r'\s+([~\-?]all")', r' \1', new_content)

            if content == new_content:
                return (False, "no se realizaron cambios")

            f.seek(0)
            f.write(new_content)
            f.truncate()

            return (True, f"mailbaby {action_msg} correctamente")

    except Exception as e:
        return (False, f"error al procesar: {str(e)}")


def main():
    print("=== Gestión de registros Mailbaby en SPF ===")
    print("1. Agregar include:relay.mailbaby.net")
    print("2. Eliminar include:relay.mailbaby.net")

    choice = input("Seleccione una opción (1/2): ").strip()

    if choice == '1':
        action = 'add'
        action_desc = "AGREGAR"
    elif choice == '2':
            action = 'remove'
            action_desc = "ELIMINAR"
    else:
        print("Opción no válida")
        exit(1)

    print(f"\n=== Confirmación ===")
    confirm = input(f"¿Está seguro que desea {action_desc} mailbaby en TODOS los dominios? (s/n): ").lower()
    if confirm != 's':
        print("Operación cancelada")
        exit(0)

    print(f"\n=== Iniciando proceso para {action_desc} mailbaby ===")
    domains = get_active_domains()
    print(f"Dominios encontrados: {len(domains)}")

    updated = 0
    no_changes = []

    for domain in domains:
        zone_file = f"/var/named/{domain}.db"
        if not os.path.exists(zone_file):
            no_changes.append((domain, "archivo de zona no encontrado"))
            continue

        success, message = modify_spf(zone_file, action)
        if success:
            updated += 1
            print(f"[UPDATED] {zone_file}: {message}")
        else:
            no_changes.append((domain, message))


    if no_changes:
        print("\n=== Detalle de dominios no modificados ===")
        for domain, reason in no_changes:
            print(f"- {domain}: {reason}")

    print("\n=== Resumen ===")
    print(f"Dominios procesados: {len(domains)}")
    print(f"Registros SPF modificados: {updated}")
    print(f"Dominios sin cambios: {len(no_changes)}")



    if __name__ == "__main__":
        main()
