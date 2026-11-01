<?php
/*error_reporting(0);
ini_set('display_errors', 0);

$to = "vms.vms007@yandex.ru";
$subjectFromSite = "🚨 Новая заявка на аренду спецтехники — ВМС-Груп";

if ($_SERVER["REQUEST_METHOD"] == "POST") {
    
    $equipment = 'Не указано';
    $possible_keys = ['equipment', 'Вид техники', 'tech', 'cranes', 'kran', 'tehnika', 'equipment_type', 'machinery'];
    
    foreach ($possible_keys as $key) {
        if (!empty($_POST[$key])) {
            $val = $_POST[$key];
            $equipment = is_array($val) ? implode(', ', $val) : $val;
            break;
        }
    }
    
    if ($equipment === 'Не указано' && !empty($_POST)) {
        foreach ($_POST as $k => $v) {
            $k_lower = mb_strtolower($k);
            if (strpos($k_lower, 'техник') !== false || strpos($k_lower, 'kran') !== false || strpos($k_lower, 'equip') !== false || strpos($k_lower, 'машин') !== false) {
                $equipment = is_array($v) ? implode(', ', $v) : $v;
                break;
            }
        }
    }
    $equipment = htmlspecialchars(trim($equipment), ENT_QUOTES, 'UTF-8');

    // Остальные поля формы
    $task = !empty($_POST['Задача']) ? trim($_POST['Задача']) : (!empty($_POST['task']) ? trim($_POST['task']) : (!empty($_POST['message']) ? trim($_POST['message']) : 'Не указана'));
    $task = htmlspecialchars($task, ENT_QUOTES, 'UTF-8');

    $name = !empty($_POST['Имя']) ? trim($_POST['Имя']) : (!empty($_POST['name']) ? trim($_POST['name']) : 'Не указано');
    $name = htmlspecialchars($name, ENT_QUOTES, 'UTF-8');

    $contactType = !empty($_POST['Способ связи']) ? trim($_POST['Способ связи']) : 'Телефон';
    $contactType = htmlspecialchars($contactType, ENT_QUOTES, 'UTF-8');

    $contact = !empty($_POST['Контакт']) ? trim($_POST['Контакт']) : (!empty($_POST['contact']) ? trim($_POST['contact']) : 'Не указан');
    $contact = htmlspecialchars($contact, ENT_QUOTES, 'UTF-8');

    $source = !empty($_POST['Страница-источник']) ? htmlspecialchars(trim($_POST['Страница-источник']), ENT_QUOTES, 'UTF-8') : '/index.html';

    // Ссылка на ваш логотип
    $logoUrl = "https://vms-stroy.ru/logo.png";

    // HTML-тело письма
    $message = '
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Новая заявка ВМС-Груп</title>
    </head>
    <body style="font-family: Arial, sans-serif; background-color: #f4f4f5; margin: 0; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.08);">
            
            <!-- Шапка письма с логотипом справа и текстом слева -->
            <div style="background-color: #FFD600; padding: 22px 25px;">
                <table style="width: 100%; border-collapse: collapse;">
                    <tr>
                        <td style="text-align: left; vertical-align: middle;">
                            <span style="font-size: 11px; font-weight: bold; letter-spacing: 1px; color: #171717; background: rgba(0,0,0,0.08); padding: 4px 10px; border-radius: 20px;">ООО «ВМС-ГРУП»</span>
                            <h2 style="margin: 10px 0 0 0; color: #171717; font-size: 22px;">Новая заявка с сайта!</h2>
                        </td>
                        <td style="text-align: right; vertical-align: middle; width: 120px;">
                            <img src="' . $logoUrl . '" alt="Логотип" width="100" style="display: block; max-height: 45px; width: auto; border: 0; margin-left: auto;">
                        </td>
                    </tr>
                </table>
            </div>

            <!-- Таблица с данными заявки -->
            <div style="padding: 25px;">
                <table style="width: 100%; border-collapse: collapse; font-size: 14px; color: #333333;">
                    <tr style="border-bottom: 1px solid #eeeeee;">
                        <td style="padding: 12px 10px; font-weight: bold; width: 35%; color: #666666; background-color: #fafafa;">Вид техники</td>
                        <td style="padding: 12px 10px; font-weight: bold; color: #171717; font-size: 15px;">' . $equipment . '</td>
                    </tr>
                    <tr style="border-bottom: 1px solid #eeeeee;">
                        <td style="padding: 12px 10px; font-weight: bold; color: #666666; background-color: #fafafa;">Задача</td>
                        <td style="padding: 12px 10px; color: #171717;">' . nl2br($task) . '</td>
                    </tr>
                    <tr style="border-bottom: 1px solid #eeeeee;">
                        <td style="padding: 12px 10px; font-weight: bold; color: #666666; background-color: #fafafa;">Имя клиента</td>
                        <td style="padding: 12px 10px; font-weight: bold; color: #171717;">' . $name . '</td>
                    </tr>
                    <tr style="border-bottom: 1px solid #eeeeee;">
                        <td style="padding: 12px 10px; font-weight: bold; color: #666666; background-color: #fafafa;">Способ связи</td>
                        <td style="padding: 12px 10px; color: #171717;">' . $contactType . '</td>
                    </tr>
                    <tr style="border-bottom: 1px solid #eeeeee;">
                        <td style="padding: 12px 10px; font-weight: bold; color: #666666; background-color: #fafafa;">Контакт</td>
                        <td style="padding: 12px 10px; font-weight: bold; color: #d90000; font-size: 16px;">' . $contact . '</td>
                    </tr>
                    <tr>
                        <td style="padding: 12px 10px; font-weight: bold; color: #666666; background-color: #fafafa;">Страница</td>
                        <td style="padding: 12px 10px; color: #888888; font-size: 13px;">' . $source . '</td>
                    </tr>
                </table>
            </div>

            <!-- Подвал письма -->
            <div style="background-color: #fafafa; padding: 15px 25px; text-align: center; font-size: 12px; color: #888888; border-top: 1px solid #eeeeee;">
                ООО «ВМС-Груп» — Аренда спецтехники
            </div>
        </div>
    </body>
    </html>
    ';

    // Заголовки письма
    $headers = "MIME-Version: 1.0\r\n";
    $headers .= "Content-Type: text/html; charset=UTF-8\r\n";
    
    $fromName = "=?UTF-8?B?" . base64_encode("ООО «ВМС-Груп»") . "?=";
    $headers .= "From: " . $fromName . " <no-reply@" . $_SERVER['HTTP_HOST'] . ">\r\n";
    $headers .= "Reply-To: " . $contact . "\r\n";
    $headers .= "X-Mailer: PHP/" . phpversion() . "\r\n";

    $encodedSubject = "=?UTF-8?B?" . base64_encode($subjectFromSite) . "?=";

    if (mail($to, $encodedSubject, $message, $headers)) {
        http_response_code(200);
        echo json_encode(["success" => true]);
    } else {
        http_response_code(500);
        echo json_encode(["success" => false, "error" => "Mail failed"]);
    }
} else {
    http_response_code(403);
    echo "Access denied";
}*/
?>