import numpy as np

from sklearn.metrics import confusion_matrix
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score

# A template script containing some utility functions measuring standard metrics to evaluate the generalization performance of a model.

# Utility function computing the confusion matrix, the accuracy, precision, recall, and F1 score for the predictions and the labels.
def compute_descriptors(Y, P):
    Yp = np.asarray(Y).reshape(-1)
    Pp = np.argmax(P, axis=1)

    cm = confusion_matrix(Yp, Pp)
    accuracy = accuracy_score(Yp, Pp)

    average = "binary" if P.shape[1] == 2 else "macro"
    prec = precision_score(Yp, Pp, average=average)
    rec = recall_score(Yp, Pp, average=average)
    f1 = f1_score(Yp, Pp, average=average)

    return cm, accuracy, prec, rec, f1

# Utility function computing the average of the score over multiple data folds
def avg_fold_res(list_res, out_file_name):
    cm_v = np.zeros(list_res[0][0].shape)
    accuracy_v = 0
    prec_v = 0
    rec_v = 0
    f1_v = 0
    cm_t = np.zeros(list_res[0][0].shape)
    accuracy_t = 0
    prec_t = 0
    rec_t = 0
    f1_t = 0
    for i in range(len(list_res)):
        cm_v = cm_v + list_res[i][0]
        accuracy_v = accuracy_v + list_res[i][1]
        prec_v = prec_v + list_res[i][2]
        rec_v = rec_v + list_res[i][3]
        f1_v = f1_v + list_res[i][4]
        cm_t = cm_t + list_res[i][5]
        accuracy_t = accuracy_t + list_res[i][6]
        prec_t = prec_t + list_res[i][7]
        rec_t = rec_t + list_res[i][8]
        f1_t = f1_t + list_res[i][9]

    accuracy_v = accuracy_v / len(list_res)
    prec_v = prec_v / len(list_res)
    rec_v = rec_v / len(list_res)
    f1_v = f1_v / len(list_res)

    accuracy_t = accuracy_t / len(list_res)
    prec_t = prec_t / len(list_res)
    rec_t = rec_t / len(list_res)
    f1_t = f1_t / len(list_res)

    with open(out_file_name+".txt", 'a') as the_file:
        the_file.write("VALIDATION: "+str(accuracy_v) + " ")
        the_file.write(str(prec_v) + " ")
        the_file.write(str(rec_v) + " ")
        the_file.write(str(f1_v) + "\n")
        the_file.write("TEST: " + str(accuracy_t) + " ")
        the_file.write(str(prec_t) + " ")
        the_file.write(str(rec_t) + " ")
        the_file.write(str(f1_t) + "\n")

    return cm_v, accuracy_v, prec_v, rec_v, f1_v, cm_t, accuracy_t, prec_t, rec_t, f1_t

