$trainPid = 29640
$project = 'A:\ThirdEye_AI_Cricket_YOLO_Upgrade\ThirdEye_AI_Cricket_YOLO_Upgrade'
$note = Join-Path $project 'training_complete_notification.txt'
try {
    Wait-Process -Id $trainPid -ErrorAction Stop
    $time = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    $model = Join-Path $project 'models\best.pt'
    $message = "YOLO training process $trainPid completed at $time. Check train_datasets2_stdout.log and models\best.pt."
    Set-Content -Path $note -Value $message
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show($message, 'ThirdEye Training Complete') | Out-Null
} catch {
    $time = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Set-Content -Path $note -Value "Training watcher stopped at $time. Process $trainPid was not found or could not be watched."
}
