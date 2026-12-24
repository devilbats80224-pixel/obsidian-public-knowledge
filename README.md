# 公開技術知識庫

這是經過去識別化、專門供公開閱讀與驗證的通用技術知識庫。內容為重新整理的技術方法、工作流程與驗收原則，不是私人筆記庫的鏡像、備份或原始歷史。

## 導覽

- [記憶整理與證據管理](notes/knowledge-and-evidence.md)
- [軟體開發、驗收與部署](notes/software-delivery.md)
- [環境與儲存維護](notes/storage-and-runtime.md)
- [技術文件翻譯與校對](notes/document-translation.md)
- [資料表單與共用工具設計](notes/shared-work-tools.md)
- [離線模擬及資料一致性](notes/simulation-validation.md)

## 公開範圍

只收錄可公開的通用方法及重新撰寫的範例。私人原稿、對話、履歷、個人資訊、帳戶憑證、內部環境細節與專屬運行資料不在此 Repo；私人筆記的正本及歷史另行保護，不由此倉庫覆寫或同步回去。

加入內容前，請依 [公開檢查規範](PUBLIC_SCOPE.md) 確認可公開性。所有實質變更走分支及 PR；只有當前版本的必要檢查通過才合併。

## 本機驗證

```sh
python3 -B -m unittest discover -s checks -p 'test_*.py' -v
python3 -B checks/validate_public.py
```

CI 檢查的是這個公開倉庫的檔案與規則，不代表私人筆記的驗收、同步或備份已完成。
