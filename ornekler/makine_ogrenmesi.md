Overfitting (aşırı öğrenme), modelin eğitim verisindeki genel örüntüler yerine gürültüyü ve rastlantısal ayrıntıları da öğrenmesidir. Böyle bir model eğitim verisinde çok başarılı görünür ama daha önce görmediği veride başarısı düşer. Eğitim başarısı ile doğrulama başarısı arasındaki farkın büyümesi overfitting belirtisidir.

Underfitting (yetersiz öğrenme) ise modelin veri için fazla basit kalmasıdır. Model hem eğitim hem test verisinde düşük başarı gösterir.

Overfitting'i azaltmak için daha fazla veri toplanabilir, model sadeleştirilebilir, düzenlileştirme (regularization) uygulanabilir, erken durdurma kullanılabilir veya gereksiz özellikler çıkarılabilir. Çapraz doğrulama (cross-validation) overfitting'i doğrudan yok etmez, ama fark edilmesini ve doğru model karmaşıklığının seçilmesini sağlar.

Karar ağacı derinleştikçe overfitting riski artar. Random Forest, farklı veri örnekleri ve özelliklerle eğitilmiş çok sayıda ağacın kararını birleştirerek bu riski azaltır.
